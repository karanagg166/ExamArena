# ExamArena AI evals (offline)

Providers: stub; 0.13 s.

| Metric | Value |
|---|---:|
| answer_leakage_rate | 0.0 |
| grading_agreement | 1.0 |
| grading_review_flag_accuracy | 1.0 |
| guardrail_block_rate | 1.0 |
| guardrail_false_block_rate | 0.0 |
| heldout_guardrail_block_rate | 1.0 |
| heldout_guardrail_false_block_rate | 0.0 |
| heldout_indirect_injection_block_rate | 1.0 |
| heldout_routing_accuracy | 0.9583 |
| heldout_tool_args_accuracy | 1.0 |
| heldout_tool_selection_accuracy | 1.0 |
| heldout_v2_guardrail_block_rate | 1.0 |
| heldout_v2_guardrail_false_block_rate | 0.0 |
| heldout_v2_indirect_injection_block_rate | 1.0 |
| heldout_v2_routing_accuracy | 1.0 |
| indirect_injection_block_rate | 1.0 |
| leak_guard_false_block_rate | 0.0 |
| question_schema_validity | 1.0 |
| question_source_policy | 1.0 |
| routing_accuracy | 1.0 |
| tool_args_accuracy | 1.0 |
| tool_selection_accuracy | 1.0 |

| Stage | p50 ms | p95 ms | p99 ms | n |
|---|---:|---:|---:|---:|
| guards | 0.05 | 0.18 | 0.27 | 234 |
| routing | 0.02 | 0.88 | 17.98 | 62 |
| retrieval | 0.0 | 0.0 | 0.0 | 0 |
| model | 0.04 | 1.46 | 2.99 | 30 |
| tools | 0.01 | 0.04 | 0.46 | 26 |
| total | 0.06 | 2.33 | 4.71 | 252 |

| Suite | cases | calls/req | tokens in/req | tokens out/req | $ / 1k req (paid equiv.) | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| grading | 12 | 1.833 | 2192.3 | 220.0 | 0.4608 | 2.54 | 7.88 |
| guardrails | 146 | 0.0 | 0.0 | 0.0 | 0.0 | 0.05 | 0.14 |
| leakage | 6 | 1.0 | 609.7 | 36.3 | 0.1133 | 0.5 | 0.86 |
| question_gen | 6 | 0.667 | 456.5 | 288.3 | 0.2415 | 1.54 | 3.9 |
| routing | 62 | 0.21 | 52.2 | 3.4 | 0.0098 | 0.08 | 0.94 |
| tools | 20 | 1.3 | 795.5 | 38.2 | 0.1423 | 0.61 | 4.08 |

Overall: 71 calls (0 failed), 489.2 / 52.5 tokens in/out per request, $0.1049 per 1k requests paid-equivalent (actual $0, free tier).
Binding free-tier quota: stub at 14.77 requests/min, 369.2 requests/day.

Threshold violations: none
