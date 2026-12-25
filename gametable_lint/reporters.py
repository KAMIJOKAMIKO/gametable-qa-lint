"""Output formatters: CLI table, JSON, Markdown (GitHub Actions), and dark-mode HTML."""
from __future__ import annotations

import html
import json

from .engine import LintReport


def format_cli(report: LintReport) -> str:
    status = "PASS" if report.passed else "FAIL"
    lines = [
        "=" * 76,
        f"  GameTable QA Lint | Project: {report.project_name} | Status: {status}",
        f"  Tables: {report.tables_checked} | Rows: {report.rows_checked} | "
        f"Errors: {report.error_count} | Warnings: {report.warning_count}",
        "=" * 76,
    ]
    if not report.findings:
        lines.append("  All static config-table QA checks passed with 0 findings.")
    else:
        for idx, f in enumerate(report.findings, start=1):
            lines.append(
                f"  [{idx:02d}] [{f.severity}] ({f.rule}) {f.table}::{f.row_id}.{f.field} -> {f.message}"
            )
    lines.append("=" * 76)
    return "\n".join(lines)


def format_json(report: LintReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2)


def format_markdown(report: LintReport) -> str:
    badge = "✅ PASS" if report.passed else "❌ FAIL"
    lines = [
        f"## 🔍 GameTable QA Lint Report — `{report.project_name}` ({badge})",
        "",
        f"- **Tables Checked**: {report.tables_checked}",
        f"- **Rows Checked**: {report.rows_checked}",
        f"- **Errors**: {report.error_count} | **Warnings**: {report.warning_count}",
        "",
    ]
    if not report.findings:
        lines.append("> 🎉 Zero static config-table issues detected.")
        return "\n".join(lines)

    lines.extend([
        "| Severity | Rule | Table | Row ID | Field | Message |",
        "| :--- | :--- | :--- | :--- | :--- | :--- |",
    ])
    for f in report.findings:
        sev = "🔴 ERROR" if f.severity == "ERROR" else "🟡 WARNING"
        msg = f.message.replace("|", "\\|")
        lines.append(f"| {sev} | `{f.rule}` | `{f.table}` | `{f.row_id}` | `{f.field}` | {msg} |")
    return "\n".join(lines)


def format_html(report: LintReport) -> str:
    status_label = "PASS" if report.passed else "FAIL"
    status_color = "#10b981" if report.passed else "#f43f5e"
    rows_html = []
    for f in report.findings:
        badge_cls = "err" if f.severity == "ERROR" else "warn"
        rows_html.append(
            "<tr>"
            f"<td><span class='badge {badge_cls}'>{html.escape(f.severity)}</span></td>"
            f"<td><code>{html.escape(f.rule)}</code></td>"
            f"<td><code>{html.escape(f.table)}</code></td>"
            f"<td><code>{html.escape(f.row_id)}</code></td>"
            f"<td><code>{html.escape(f.field)}</code></td>"
            f"<td>{html.escape(f.message)}</td>"
            "</tr>"
        )
    table_body = (
        "\n".join(rows_html)
        if rows_html
        else "<tr><td colspan='6' style='text-align:center;color:#34d399;padding:24px'>All static config-table QA checks passed with 0 findings.</td></tr>"
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>GameTable QA Lint Report — {html.escape(report.project_name)}</title>
  <style>
    body {{ font-family: "Segoe UI", system-ui, sans-serif; background: #0b1120; color: #e2e8f0; margin: 0; padding: 32px; }}
    .wrap {{ max-width: 1120px; margin: 0 auto; }}
    .header {{ display: flex; justify-content: space-between; align-items: center; padding: 22px 26px; border-radius: 16px; background: #111c33; border: 1px solid #1e293b; margin-bottom: 20px; }}
    .status {{ font-weight: 800; padding: 6px 16px; border-radius: 999px; background: {status_color}22; color: {status_color}; border: 1px solid {status_color}; }}
    .kpis {{ display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 20px; }}
    .kpi {{ background: #111c33; border: 1px solid #1e293b; border-radius: 12px; padding: 16px; text-align: center; }}
    .kpi strong {{ display: block; font-size: 26px; color: #38bdf8; }}
    .kpi span {{ font-size: 12px; color: #94a3b8; }}
    table {{ width: 100%; border-collapse: collapse; background: #111c33; border-radius: 12px; overflow: hidden; font-size: 13px; }}
    th, td {{ padding: 11px 12px; border-bottom: 1px solid #1e293b; text-align: left; }}
    th {{ background: #172542; color: #7dd3fc; }}
    code {{ background: #0f172a; padding: 2px 6px; border-radius: 4px; color: #fde047; }}
    .badge {{ font-size: 11px; font-weight: 800; padding: 2px 8px; border-radius: 999px; }}
    .badge.err {{ background: #f43f5e25; color: #fda4af; border: 1px solid #f43f5e; }}
    .badge.warn {{ background: #f59e0b25; color: #fde68a; border: 1px solid #f59e0b; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="header">
      <div>
        <h1 style="margin:0;font-size:22px">GameTable QA Lint Report</h1>
        <div style="color:#94a3b8;font-size:13px;margin-top:4px">Project: {html.escape(report.project_name)}</div>
      </div>
      <div class="status">{status_label}</div>
    </div>
    <div class="kpis">
      <div class="kpi"><strong>{report.tables_checked}</strong><span>Tables Checked</span></div>
      <div class="kpi"><strong>{report.rows_checked}</strong><span>Rows Checked</span></div>
      <div class="kpi"><strong style="color:#fb7185">{report.error_count}</strong><span>Errors</span></div>
      <div class="kpi"><strong style="color:#facc15">{report.warning_count}</strong><span>Warnings</span></div>
    </div>
    <table>
      <thead>
        <tr><th>Severity</th><th>Rule</th><th>Table</th><th>Row ID</th><th>Field</th><th>Message</th></tr>
      </thead>
      <tbody>
        {table_body}
      </tbody>
    </table>
  </div>
</body>
</html>
"""
