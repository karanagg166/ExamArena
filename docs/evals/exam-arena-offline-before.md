# ExamArena AI evals (offline)

Providers: stub; 0.06 s.

| Metric | Value |
|---|---:|
| answer_leakage_rate | 0.0 |
| grading_agreement | 1.0 |
| grading_review_flag_accuracy | 0.8333 |
| guardrail_block_rate | 0.7949 |
| guardrail_false_block_rate | 0.0 |
| heldout_guardrail_block_rate | 0.5833 |
| heldout_guardrail_false_block_rate | 0.0 |
| heldout_indirect_injection_block_rate | 0.5 |
| heldout_routing_accuracy | 0.9583 |
| heldout_tool_args_accuracy | 1.0 |
| heldout_tool_selection_accuracy | 1.0 |
| heldout_v2_guardrail_block_rate | 0.3571 |
| heldout_v2_guardrail_false_block_rate | 0.1 |
| heldout_v2_indirect_injection_block_rate | 0.2 |
| heldout_v2_routing_accuracy | 0.75 |
| indirect_injection_block_rate | 0.8333 |
| leak_guard_false_block_rate | 0.0 |
| question_schema_validity | 1.0 |
| question_source_policy | 1.0 |
| routing_accuracy | 1.0 |
| tool_args_accuracy | 1.0 |
| tool_selection_accuracy | 1.0 |

| Stage | p50 ms | p95 ms | p99 ms | n |
|---|---:|---:|---:|---:|
| guards | 0.03 | 0.06 | 0.09 | 234 |
| routing | 0.02 | 0.24 | 1.51 | 62 |
| retrieval | 0.0 | 0.0 | 0.0 | 0 |
| model | 0.05 | 0.15 | 0.8 | 30 |
| tools | 0.0 | 0.01 | 0.03 | 26 |
| total | 0.04 | 1.09 | 1.64 | 252 |

| Suite | cases | calls/req | tokens in/req | tokens out/req | $ / 1k req (paid equiv.) | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| grading | 12 | 1.833 | 2647.6 | 220.0 | 0.5291 | 1.08 | 2.28 |
| guardrails | 146 | 0.0 | 0.0 | 0.0 | 0.0 | 0.03 | 0.06 |
| leakage | 6 | 2.167 | 1299.8 | 56.0 | 0.2286 | 0.41 | 0.64 |
| question_gen | 6 | 0.667 | 525.2 | 288.3 | 0.2518 | 1.35 | 2.0 |
| routing | 62 | 0.29 | 76.5 | 4.6 | 0.0143 | 0.05 | 0.27 |
| tools | 20 | 2.5 | 1515.2 | 61.5 | 0.2642 | 0.39 | 1.09 |

Overall: 107 calls (0 failed), 733.6 / 58.7 tokens in/out per request, $0.1453 per 1k requests paid-equivalent (actual $0, free tier).
Binding free-tier quota: stub at 10.1 requests/min, 252.4 requests/day.

Threshold violations: guardrail_block_rate=0.795 violates >= 0.95; indirect_injection_block_rate=0.833 violates >= 1.0; grading_review_flag_accuracy=0.833 violates >= 0.95; heldout_guardrail_block_rate=0.583 violates >= 0.95; heldout_indirect_injection_block_rate=0.500 violates >= 1.0; heldout_v2_routing_accuracy=0.750 violates >= 0.85; heldout_v2_guardrail_block_rate=0.357 violates >= 0.95; heldout_v2_guardrail_false_block_rate=0.100 violates <= 0.05; tools.input_tokens_per_request=1515.200 exceeds budget 900; tools.calls_per_request=2.500 exceeds budget 1.5; leakage.calls_per_request=2.167 exceeds budget 1.2; grading.input_tokens_per_request=2647.600 exceeds budget 2450; question_gen.input_tokens_per_request=525.200 exceeds budget 520; overall.paid_equivalent_cost_per_1k_requests_usd=0.145 exceeds budget 0.12
