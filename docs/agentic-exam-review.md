# Agent-assisted subjective grading and exam review

## High-level design

Teacher authoring supplies the question, reference answer, and weighted criteria. A submitted answer enters the existing teacher grading API. The scorer writes a rubric proposal. An independent second-reader prompt re-scores the same material without the first proposal. Server-side validation checks both responses before the grading API can save a draft. Teachers approve regular proposals or enter a manual grade when confidence is low. The release endpoint keeps results private until pending subjective marks are resolved.

```mermaid
flowchart LR
    R[Teacher rubric] --> G[Grading API]
    A[Submitted answer] --> G
    G --> S[Scorer]
    S --> V[Score validation]
    V --> M[Independent moderator]
    M --> C[Per-criterion comparison]
    C --> D[Teacher-only draft]
    D --> T[Teacher grading decision]
    T --> E[Results and reports]
    B[Browser signal] --> P[Attempt API]
    P --> E
```

## Low-level design

- The rubric tool normalizes criterion names and validates weights. Newly authored criteria must add up to the question total. Existing over-weighted rubrics are flagged for manual grading.
- The prompt builder escapes grading delimiters, caps answer and question context, and omits exam title, student identity fields, and proctoring metadata. Submitted text and teaching materials still reach the configured Cohere provider when a teacher requests evaluation.
- The score validator checks finite numbers, one row per criterion, criterion bounds, and consistency with the total. Moderation compares individual criteria, including cases where offsetting errors produce the same total. The two prompts use the same configured Cohere model and can share its blind spots.
- Model responses can supply a draft only. The application controls the workflow and grants the agents no database, network browsing, file, roster, or grade-finalization tools. Teacher grade writes serialize by attempt.
- Proctoring warnings are authenticated and limited to active attempts. An event ID deduplicates retries per actor and attempt. The warning count and audit entry share one transaction. Client browser events can be missed or reported incorrectly, for example when an accessibility tool or system alert changes focus.
- Excel and PDF exports use existing exam management permissions. Reports show pending grading and reported proctoring signals. Downloads use private, non-cacheable responses.

## Real-world calibration examples

| Scenario | Credit criteria | Moderation cases |
| --- | --- | --- |
| Clinic bookings dashboard | Composite index follows access pattern, explains write/storage cost | Full credit, partial credit, contradiction, equal-total criterion disagreement |
| Ticket reservation | Atomic reservation, retries, idempotency | Capacity race and a repeated request |
| Proctored assessment | Browser tab/fullscreen events, transport and audit record | Duplicate report, unknown event, cross-student access, closed attempt |

The offline pytest evals script model outputs to verify workflow behavior. They measure guardrail enforcement, routing, and scoring invariants. Provider accuracy requires a separate calibration run on synthetic answers and teacher-labeled expected marks. Cohere's response contract is described in its [structured output documentation](https://docs.cohere.com/v2/docs/structured-outputs).

## Multi-agent layer

Grading now runs through the multi-provider gateway in live mode (Groq, Gemini, Cohere with fallback). It is one of five agents behind the supervisor described in [ai-agents.md](ai-agents.md). The offline eval runner (`python -m app.ai.evals`) replaces the pytest-only calibration as the regression gate for routing, guardrails, leakage and grading agreement.
