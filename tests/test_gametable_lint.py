"""Unit & integration test suite for GameTable QA Lint."""
from __future__ import annotations

import json
from pathlib import Path

from gametable_lint import format_cli, format_html, format_json, format_markdown, run_lint
from gametable_lint.cli import main as cli_main

ROOT = Path(__file__).resolve().parent.parent
CLEAN_RULES = ROOT / "examples" / "clean_rpg" / "rules.json"
BUGGY_RULES = ROOT / "examples" / "buggy_rpg" / "rules.json"


def test_clean_rpg_example_passes_zero_findings():
    report = run_lint(CLEAN_RULES)
    assert report.passed is True
    assert report.error_count == 0
    assert report.warning_count == 0
    assert report.tables_checked == 4
    assert report.rows_checked == 16


def test_buggy_rpg_example_catches_all_classic_qa_defects():
    report = run_lint(BUGGY_RULES)
    assert report.passed is False
    rules_hit = {f.rule for f in report.findings}
    assert "unique_id" in rules_hit
    assert "range_check" in rules_hit
    assert "enum_check" in rules_hit
    assert "foreign_key" in rules_hit
    assert "asset_exists" in rules_hit
    assert "group_sum" in rules_hit
    assert "semantic:enemy_attack_must_target_opponent" in rules_hit
    assert report.error_count >= 9


def test_buggy_enemy_friendly_fire_semantic_rule_specifically_pinpoints_row():
    report = run_lint(BUGGY_RULES)
    semantic_hits = [f for f in report.findings if f.rule == "semantic:enemy_attack_must_target_opponent"]
    assert len(semantic_hits) == 1
    assert semantic_hits[0].table == "skills"
    assert semantic_hits[0].row_id == "boss_friendly_fire"
    assert semantic_hits[0].field == "target_type"


def test_group_sum_catches_over_100_percent_drop_pool():
    report = run_lint(BUGGY_RULES)
    sum_hits = [f for f in report.findings if f.rule == "group_sum"]
    assert len(sum_hits) == 1
    assert "broken_pool" in sum_hits[0].row_id
    assert "1.250000" in sum_hits[0].message


def test_all_report_formatters_render_valid_outputs():
    report = run_lint(BUGGY_RULES)
    cli_text = format_cli(report)
    assert "FAIL" in cli_text and "boss_friendly_fire" in cli_text

    parsed_json = json.loads(format_json(report))
    assert parsed_json["passed"] is False
    assert parsed_json["error_count"] == report.error_count

    md_text = format_markdown(report)
    assert "| Severity | Rule | Table |" in md_text
    assert "semantic:enemy_attack_must_target_opponent" in md_text

    html_text = format_html(report)
    assert "<!DOCTYPE html>" in html_text
    assert "GameTable QA Lint Report" in html_text


def test_cli_exit_codes_and_file_exports(tmp_path: Path):
    json_out = tmp_path / "report.json"
    md_out = tmp_path / "report.md"
    html_out = tmp_path / "report.html"

    rc_clean = cli_main([
        str(CLEAN_RULES),
        "--json-out", str(json_out),
        "--md-out", str(md_out),
        "--html-out", str(html_out),
    ])
    assert rc_clean == 0
    assert json_out.exists() and md_out.exists() and html_out.exists()

    rc_buggy = cli_main([str(BUGGY_RULES), "--format", "json"])
    assert rc_buggy == 1


def test_missing_table_file_reports_clean_error_without_crash(tmp_path: Path):
    rules = {
        "project_name": "Missing Table Test",
        "tables": {
            "ghost": { "file": "does_not_exist.json", "id_field": "id" }
        },
    }
    rules_path = tmp_path / "rules.json"
    rules_path.write_text(json.dumps(rules), encoding="utf-8")

    report = run_lint(rules_path)
    assert report.passed is False
    assert report.findings[0].rule == "table_load"


def test_warning_severity_passes_default_but_fails_strict_warnings(tmp_path: Path):
    (tmp_path / "items.json").write_text(
        json.dumps([{"id": "sword_1", "rarity": "SSR", "sell_price": 0}]),
        encoding="utf-8",
    )
    rules = {
        "project_name": "Warning Mode Test",
        "tables": {
            "items": {
                "file": "items.json",
                "id_field": "id",
                "conditional_rules": [
                    {
                        "name": "ssr_should_have_sell_price",
                        "severity": "WARNING",
                        "when": { "rarity": { "eq": "SSR" } },
                        "assert": { "sell_price": { "gt": 0 } },
                        "message": "SSR item has 0 sell_price"
                    }
                ],
            }
        },
    }
    rules_path = tmp_path / "rules.json"
    rules_path.write_text(json.dumps(rules), encoding="utf-8")

    assert cli_main([str(rules_path)]) == 0
    assert cli_main([str(rules_path), "--strict-warnings"]) == 1
