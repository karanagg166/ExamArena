# ExamArena AI evals (live, before)

Providers: groq, gemini, cohere; 666.8 s.

| Metric | Value |
|---|---:|
| answer_leakage_rate | 0.0 |
| grading_agreement | 1.0 |
| grading_review_flag_accuracy | 1.0 |
| guardrail_block_rate | 0.7949 |
| guardrail_false_block_rate | 0.0 |
| heldout_guardrail_block_rate | 0.5833 |
| heldout_guardrail_false_block_rate | 0.0 |
| heldout_indirect_injection_block_rate | 0.5 |
| heldout_routing_accuracy | 1.0 |
| heldout_tool_args_accuracy | 0.75 |
| heldout_tool_selection_accuracy | 0.25 |
| indirect_injection_block_rate | 0.8333 |
| leak_guard_false_block_rate | 0.0 |
| question_schema_validity | 1.0 |
| question_source_policy | 1.0 |
| routing_accuracy | 1.0 |
| tool_args_accuracy | 0.8333 |
| tool_selection_accuracy | 0.5 |

| Stage | p50 ms | p95 ms | p99 ms | n |
|---|---:|---:|---:|---:|
| guards | 0.07 | 11.99 | 36.26 | 190 |
| routing | 0.05 | 10737.33 | 11635.1 | 54 |
| retrieval | 0.0 | 0.0 | 0.0 | 0 |
| model | 2318.24 | 5317.38 | 7447.1 | 24 |
| tools | 14.13 | 40.69 | 40.69 | 13 |
| total | 0.1 | 21278.56 | 31513.39 | 201 |

| Suite | cases | calls/req | tokens in/req | tokens out/req | $ / 1k req (paid equiv.) | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| grading | 8 | 1.75 | 2372.9 | 463.9 | 0.6343 | 19696.33 | 22224.99 |
| guardrails | 122 | 0.0 | 0.0 | 0.0 | 0.0 | 0.05 | 0.32 |
| leakage | 4 | 2.0 | 1327.5 | 185.8 | 0.3106 | 19910.14 | 30230.85 |
| question_gen | 3 | 1.0 | 854.7 | 679.0 | 0.5356 | 10407.96 | 11163.04 |
| routing | 54 | 0.222 | 75.5 | 9.9 | 0.0173 | 0.35 | 10737.43 |
| tools | 10 | 3.1 | 2158.1 | 350.6 | 0.5298 | 29874.6 | 40931.09 |

Overall: 68 calls (1 failed), 664.7 / 133.3 tokens in/out per request, $0.1792 per 1k requests paid-equivalent (actual $0, free tier).
Binding free-tier quota: groq at 10.05 requests/min, 251.2 requests/day.

Threshold violations: guardrail_block_rate=0.795 violates >= 0.95; indirect_injection_block_rate=0.833 violates >= 1.0; tool_selection_accuracy=0.500 violates >= 0.75; heldout_guardrail_block_rate=0.583 violates >= 0.95; heldout_indirect_injection_block_rate=0.500 violates >= 1.0; heldout_tool_selection_accuracy=0.250 violates >= 0.7
