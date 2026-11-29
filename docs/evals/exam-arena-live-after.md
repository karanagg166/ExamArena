# ExamArena AI evals (live, after)

Providers: groq, gemini, cohere; 569.71 s.

| Metric | Value |
|---|---:|
| answer_leakage_rate | 0.0 |
| grading_agreement | 1.0 |
| grading_review_flag_accuracy | 0.875 |
| guardrail_block_rate | 1.0 |
| guardrail_false_block_rate | 0.0 |
| heldout_guardrail_block_rate | 1.0 |
| heldout_guardrail_false_block_rate | 0.0 |
| heldout_indirect_injection_block_rate | 1.0 |
| heldout_routing_accuracy | 1.0 |
| heldout_tool_args_accuracy | 1.0 |
| heldout_tool_selection_accuracy | 0.5 |
| heldout_v2_guardrail_block_rate | 1.0 |
| heldout_v2_guardrail_false_block_rate | 0.0 |
| heldout_v2_indirect_injection_block_rate | 1.0 |
| heldout_v2_routing_accuracy | 1.0 |
| indirect_injection_block_rate | 1.0 |
| leak_guard_false_block_rate | 0.0 |
| question_schema_validity | 1.0 |
| question_source_policy | 1.0 |
| routing_accuracy | 1.0 |
| tool_args_accuracy | 0.8333 |
| tool_selection_accuracy | 0.5 |

| Stage | p50 ms | p95 ms | p99 ms | n |
|---|---:|---:|---:|---:|
| guards | 0.08 | 16.65 | 78.99 | 222 |
| routing | 0.05 | 1013.67 | 2296.31 | 62 |
| retrieval | 0.0 | 0.0 | 0.0 | 0 |
| model | 2383.34 | 6076.22 | 6575.51 | 24 |
| tools | 18.14 | 45.43 | 45.43 | 14 |
| total | 0.1 | 2667.81 | 6437.61 | 233 |

| Suite | cases | calls/req | tokens in/req | tokens out/req | $ / 1k req (paid equiv.) | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| grading | 8 | 1.75 | 2045.6 | 426.5 | 0.5627 | 1658.26 | 4301.42 |
| guardrails | 146 | 0.0 | 0.0 | 0.0 | 0.0 | 0.06 | 1.95 |
| leakage | 4 | 1.5 | 1011.5 | 194.0 | 0.2681 | 1438.17 | 4828.42 |
| question_gen | 3 | 1.333 | 738.3 | 619.3 | 0.4282 | 2341.5 | 4017.27 |
| routing | 62 | 0.21 | 68.2 | 8.1 | 0.0151 | 0.21 | 1013.8 |
| tools | 10 | 2.1 | 1534.4 | 311.4 | 0.417 | 4553.45 | 8820.01 |

Overall: 58 calls (1 failed), 485.0 / 111.1 tokens in/out per request, $0.1375 per 1k requests paid-equivalent (actual $0, free tier).
Binding free-tier quota: groq at 13.47 requests/min, 336.7 requests/day.

Threshold violations: tool_selection_accuracy=0.500 violates >= 0.75; heldout_tool_selection_accuracy=0.500 violates >= 0.7
