"""Markdown summary of an eval report (no prompts, completions, keys or student data)."""

from __future__ import annotations


def render_markdown(report: dict) -> str:
    perf = report["perf"]
    lines = [
        f"# ExamArena AI evals ({report['mode']}{', ' + report['label'] if report.get('label') else ''})",
        "",
        f"Providers: {', '.join(report['providers'])}; {report['seconds']} s.",
        "",
        "| Metric | Value |",
        "|---|---:|",
        *(f"| {name} | {value} |" for name, value in sorted(report["metrics"].items())),
        "",
        "| Stage | p50 ms | p95 ms | p99 ms | n |",
        "|---|---:|---:|---:|---:|",
        *(f"| {name} | {v['p50']} | {v['p95']} | {v['p99']} | {v['n']} |" for name, v in perf["stages"].items()),
        "",
        "| Suite | cases | calls/req | tokens in/req | tokens out/req | $ / 1k req (paid equiv.) | p50 ms | p95 ms |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
        *(f"| {name} | {s['cases']} | {s['calls_per_request']} | {s['input_tokens_per_request']} | "
          f"{s['output_tokens_per_request']} | {s['paid_equivalent_cost_per_1k_requests_usd']} | "
          f"{s['latency_ms']['p50']} | {s['latency_ms']['p95']} |" for name, s in perf["suites"].items()),
        "",
    ]
    overall = perf["overall"]
    binding = overall.get("binding_quota") or {}
    lines += [
        f"Overall: {overall['calls']} calls ({overall['failed_calls']} failed), "
        f"{overall['input_tokens_per_request']} / {overall['output_tokens_per_request']} tokens in/out per request, "
        f"${overall['paid_equivalent_cost_per_1k_requests_usd']} per 1k requests paid-equivalent (actual $0, free tier).",
        f"Binding free-tier quota: {binding.get('provider', '-')} at "
        f"{binding.get('requests_per_minute', '-')} requests/min, {binding.get('requests_per_day', '-')} requests/day.",
        "",
        "Threshold violations: " + ("none" if not report["threshold_violations"] else "; ".join(report["threshold_violations"])),
        "",
    ]
    return "\n".join(lines)
