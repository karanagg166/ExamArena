# ExamArena AI evals (live, after-tools-v2)

Providers: groq, gemini, cohere; 203.03 s.

| Metric | Value |
|---|---:|
| heldout_tool_args_accuracy | 1.0 |
| heldout_tool_selection_accuracy | 0.5 |
| tool_args_accuracy | 0.8333 |
| tool_selection_accuracy | 0.5 |

| Stage | p50 ms | p95 ms | p99 ms | n |
|---|---:|---:|---:|---:|
| guards | 13.41 | 44.61 | 44.61 | 10 |
| routing | 0.0 | 0.0 | 0.0 | 0 |
| retrieval | 0.0 | 0.0 | 0.0 | 0 |
| model | 2666.49 | 4078.14 | 4078.14 | 10 |
| tools | 6.39 | 27.13 | 27.13 | 10 |
| total | 2773.27 | 4776.89 | 4776.89 | 10 |

| Suite | cases | calls/req | tokens in/req | tokens out/req | $ / 1k req (paid equiv.) | p50 ms | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|
| tools | 10 | 2.2 | 1606.7 | 323.4 | 0.429 | 2773.27 | 4776.89 |

Overall: 22 calls (1 failed), 1606.7 / 323.4 tokens in/out per request, $0.429 per 1k requests paid-equivalent (actual $0, free tier).
Binding free-tier quota: groq at 4.1 requests/min, 102.6 requests/day.

Threshold violations: none
