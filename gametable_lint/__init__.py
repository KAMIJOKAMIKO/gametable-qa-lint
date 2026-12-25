"""GameTable QA Lint — Static config-table validator for RPG & turn-based games."""

__version__ = "1.0.0"

from .engine import Finding, LintReport, run_lint
from .reporters import format_cli, format_html, format_json, format_markdown

__all__ = [
    "__version__",
    "Finding",
    "LintReport",
    "run_lint",
    "format_cli",
    "format_markdown",
    "format_json",
    "format_html",
]
