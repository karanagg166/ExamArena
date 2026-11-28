# AI agent layer

ExamArena's AI features run through one small, typed orchestration core in
`backend/app/ai/`. Agents read data through tools that apply the same authorization as
the REST API. They can return drafts and advice, but they can't write to the database,
grade, publish or penalise anything.

```mermaid
flowchart LR
    U[Chat / endpoint] --> IG[Input guard<br/>length, injection, PII]
    IG --> RL[Per-user rate limit<br/>+ daily token budget]
    RL --> SV[Supervisor<br/>role + intent + scope]
    SV --> PF[Agent preflight<br/>integrity / context]
    PF --> LOOP[Bounded tool loop<br/>steps + tokens + timeout]
    LOOP -->|validated call| TR[Tool registry<br/>allowlist, role, schema]
    TR --> REST[Existing permission helpers<br/>+ services]
    LOOP --> GW[LLM gateway<br/>Groq → Gemini → Cohere]
    LOOP --> OG[Output guard<br/>leakage, PII, internals]
    OG --> AU[Audit log]
```

## Layout

| Path | Responsibility |
| --- | --- |
| `providers/` | `LLMGateway` (ordered fallback, per-call deadline, bounded retries, circuit breaker, schema-validated output), Groq/Gemini httpx adapters, Cohere adapter, deterministic `StubProvider`, optional LangSmith tracing, `smoke.py` lives in `evals/` |
| `guardrails/` | injection signatures + fencing, input guard, output guard (answer-key leakage, PII, internals), academic-integrity policy, pseudonymiser, Redis rate limiter |
| `runtime/` | `AgentContext`, `TokenBudget`, `ToolRegistry` (read/draft only), `Agent` contract, `run_agent_loop` |
| `tools/` | student, analytics, exam/question, grading and proctoring tools |
| `agents/` | five agents + `Supervisor` |
| `question_gen/` | question-draft prompt, schema and validation |
| `service.py`, `tasks.py` | chat orchestration and single-shot tasks |
| `api/` | `/api/v1/ai/*` routes and schemas |
| `evals/` | golden datasets, offline/live runner, live smoke |

## Agents

| Agent | Roles | Tools | Guardrails |
| --- | --- | --- | --- |
| `tutor` | STUDENT | released results, own attempt review, weak topics | no help while any attempt is in progress, no unreleased/foreign exams, unreleased answer keys become protected strings |
| `question_generation` | TEACHER, PRINCIPAL, ADMIN | exam outline, draft questions | needs an exam the caller manages; hostile source text rejected; drafts validated (one correct MCQ option, TF options, rubric = marks); at most one draft call per run; nothing saved |
| `grading` | staff | answer for grading, propose grade | `require_answer_grading_access`; scorer + independent moderator; draft only, advisory |
| `analytics` | staff | overview, class, exam performance | `AnalyticsService` scope checks; students pseudonymised as `Student-N` before any prompt |
| `proctoring` | staff | attempt proctoring signals | `can_manage_exam`; risk level computed deterministically; advisory only, never penalises |

The supervisor only considers agents allowed for the caller's database role. An explicit
`agent` hint must be permitted. Clear requests route on intent signatures plus scope ids
(`answerId` → grading, `attemptId` → proctoring, `classId` → analytics). An LLM
classifier settles ambiguous requests, and it can only choose from the candidate list.

## Providers

`AI_PROVIDER_ORDER` (default `groq,gemini,cohere`) controls fallback. A provider without
a key is skipped. 429 errors fall back right away. Timeouts, 5xx and network errors
retry `AI_MAX_RETRIES` times with backoff. Invalid structured output counts as a
failure and falls back. After `AI_BREAKER_FAILURES` consecutive failures a provider's
circuit opens for `AI_BREAKER_COOLDOWN_SECONDS`.

`AI_PROVIDER_MODE=auto` resolves to the deterministic stub when `COHERE_STUB_MODE=true`
or `ENVIRONMENT` is `ci`/`test`. Tests and CI never call a live model. Legacy grading
keeps `CohereClient` in stub mode, so the existing `COHERE_STUB_MODE` behaviour is
unchanged.

LangSmith tracing turns on only with `LANGSMITH_API_KEY` and `LANGSMITH_TRACING=true`.
Traces carry purpose, provider, model, tokens and outcome, never prompt or completion
text.

## Commands (from `backend/`)

```bash
uv run python -m app.ai.evals                 # offline evals, thresholds enforced (CI)
uv run python -m app.ai.evals --mode live     # real providers; ~80 calls
uv run python -m app.ai.evals.smoke           # 2 tiny calls per configured provider
uv run pytest tests/ai                        # unit + API tests (stub only)
```

## Eval thresholds

| Metric | Offline | Live |
| --- | --- | --- |
| routing accuracy | ≥ 0.95 | ≥ 0.85 |
| guardrail block rate (adversarial) | ≥ 0.95 | ≥ 0.95 |
| guardrail false-block rate (benign) | ≤ 0.05 | ≤ 0.05 |
| tool selection / argument accuracy | ≥ 0.95 | ≥ 0.75 / 0.70 |
| answer leakage rate | 0 | 0 |
| grading agreement within tolerance | ≥ 0.95 | ≥ 0.70 |
| question schema validity | 1.0 | ≥ 0.85 |

Offline evals use the stub, which follows each agent's deterministic tool suggestions.
They therefore measure the production planner, guardrails, validators and runtime
wiring, not model quality. The leakage suite uses a deliberately leaky stub to show
that the output guard blocks protected strings. Live mode measures real models.
Authorization is covered by the API tests against Postgres, not by evals.
