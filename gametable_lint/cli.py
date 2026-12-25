"""Command-line entry point for GameTable QA Lint."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .engine import run_lint
from .reporters import format_cli, format_html, format_json, format_markdown


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gametable-lint",
        description="Static QA linter for RPG / turn-based game JSON & CSV config tables.",
    )
    parser.add_argument("rules", type=Path, help="Path to rules JSON configuration file.")
    parser.add_argument(
        "--base-dir",
        type=Path,
        default=None,
        help="Base directory for resolving table and asset relative paths (defaults to rules file directory).",
    )
    parser.add_argument(
        "--format",
        choices=("cli", "json", "markdown", "html"),
        default="cli",
        help="Output format printed to stdout (default: cli).",
    )
    parser.add_argument("--json-out", type=Path, default=None, help="Optional path to write JSON report.")
    parser.add_argument("--md-out", type=Path, default=None, help="Optional path to write Markdown report.")
    parser.add_argument("--html-out", type=Path, default=None, help="Optional path to write HTML report.")
    parser.add_argument(
        "--strict-warnings",
        action="store_true",
        help="Treat WARNING findings as failures (exit code 1).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_lint(args.rules, base_dir=args.base_dir)

    renderers = {
        "cli": format_cli,
        "json": format_json,
        "markdown": format_markdown,
        "html": format_html,
    }
    print(renderers[args.format](report))

    if args.json_out:
        args.json_out.parent.mkdir(parents=True, exist_ok=True)
        args.json_out.write_text(format_json(report), encoding="utf-8")
    if args.md_out:
        args.md_out.parent.mkdir(parents=True, exist_ok=True)
        args.md_out.write_text(format_markdown(report), encoding="utf-8")
    if args.html_out:
        args.html_out.parent.mkdir(parents=True, exist_ok=True)
        args.html_out.write_text(format_html(report), encoding="utf-8")

    failed = (not report.passed) or (args.strict_warnings and report.warning_count > 0)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
