"""Core static validation rule engine for game config tables."""
from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .loader import get_nested, load_table


@dataclass
class Finding:
    severity: str  # "ERROR" | "WARNING"
    rule: str
    table: str
    row_id: str
    field: str
    message: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass
class LintReport:
    project_name: str
    tables_checked: int
    rows_checked: int
    findings: list[Finding] = field(default_factory=list)

    @property
    def error_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == "ERROR")

    @property
    def warning_count(self) -> int:
        return sum(1 for f in self.findings if f.severity == "WARNING")

    @property
    def passed(self) -> bool:
        return self.error_count == 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "project_name": self.project_name,
            "passed": self.passed,
            "tables_checked": self.tables_checked,
            "rows_checked": self.rows_checked,
            "error_count": self.error_count,
            "warning_count": self.warning_count,
            "findings": [f.to_dict() for f in self.findings],
        }


def _check_type(val: Any, expected: str) -> bool:
    if expected == "int":
        return isinstance(val, int) and not isinstance(val, bool)
    if expected == "float":
        return isinstance(val, float) and not math.isnan(val) and not math.isinf(val)
    if expected == "number":
        return (
            isinstance(val, (int, float))
            and not isinstance(val, bool)
            and not math.isnan(float(val))
            and not math.isinf(float(val))
        )
    if expected == "str":
        return isinstance(val, str)
    if expected == "bool":
        return isinstance(val, bool)
    if expected == "list":
        return isinstance(val, list)
    if expected == "dict":
        return isinstance(val, dict)
    return True


def _eval_predicate(val: Any, exists: bool, pred: dict[str, Any]) -> bool:
    if "exists" in pred:
        if bool(pred["exists"]) != exists:
            return False
    if not exists:
        return False

    if "eq" in pred and val != pred["eq"]:
        return False
    if "neq" in pred and val == pred["neq"]:
        return False
    if "in" in pred and val not in pred["in"]:
        return False
    if "not_in" in pred and val in pred["not_in"]:
        return False
    if "regex" in pred:
        if not isinstance(val, str) or re.search(pred["regex"], val) is None:
            return False

    for op_key, op_fn in (
        ("gt", lambda a, b: a > b),
        ("gte", lambda a, b: a >= b),
        ("lt", lambda a, b: a < b),
        ("lte", lambda a, b: a <= b),
    ):
        if op_key in pred:
            if not _check_type(val, "number"):
                return False
            if not op_fn(float(val), float(pred[op_key])):
                return False
    return True


def _resolve_row_id(row: dict[str, Any], id_field: str | None) -> str:
    if id_field:
        found, val = get_nested(row, id_field)
        if found and val not in (None, ""):
            return str(val)
    return f"row#{row.get('_row_index', '?')}"


def run_lint(rules_path: Path, base_dir: Path | None = None) -> LintReport:
    """Execute all configured static QA checks against target config tables."""
    rules_file = Path(rules_path).resolve()
    root_dir = Path(base_dir).resolve() if base_dir else rules_file.parent
    config = json.loads(rules_file.read_text(encoding="utf-8"))

    project_name = config.get("project_name", root_dir.name)
    tables_cfg: dict[str, dict[str, Any]] = config.get("tables", {})
    loaded_tables: dict[str, list[dict[str, Any]]] = {}
    id_index: dict[str, set[str]] = {}
    findings: list[Finding] = []

    # Phase 1: Load tables & build primary-key indices
    for table_name, tcfg in tables_cfg.items():
        try:
            rows = load_table(tcfg, root_dir)
        except Exception as exc:
            findings.append(
                Finding(
                    severity="ERROR",
                    rule="table_load",
                    table=table_name,
                    row_id="-",
                    field="-",
                    message=f"Failed to load table: {exc}",
                )
            )
            loaded_tables[table_name] = []
            id_index[table_name] = set()
            continue

        loaded_tables[table_name] = rows
        id_field = tcfg.get("id_field")
        seen_ids: set[str] = set()

        if id_field:
            for row in rows:
                found, raw_id = get_nested(row, id_field)
                if not found or raw_id in (None, ""):
                    findings.append(
                        Finding(
                            severity="ERROR",
                            rule="unique_id",
                            table=table_name,
                            row_id=_resolve_row_id(row, None),
                            field=id_field,
                            message=f"Missing primary key '{id_field}'",
                        )
                    )
                    continue
                sid = str(raw_id)
                if sid in seen_ids:
                    findings.append(
                        Finding(
                            severity="ERROR",
                            rule="unique_id",
                            table=table_name,
                            row_id=sid,
                            field=id_field,
                            message=f"Duplicate primary key '{sid}'",
                        )
                    )
                seen_ids.add(sid)
        id_index[table_name] = seen_ids

    # Phase 2: Per-table field, range, enum, asset, FK, conditional, and group-sum checks
    total_rows = 0
    for table_name, tcfg in tables_cfg.items():
        rows = loaded_tables.get(table_name, [])
        total_rows += len(rows)
        id_field = tcfg.get("id_field")

        for row in rows:
            row_id = _resolve_row_id(row, id_field)

            # Required fields
            for req in tcfg.get("required_fields", []):
                found, val = get_nested(row, req)
                if not found or val is None or val == "":
                    findings.append(
                        Finding(
                            severity="ERROR",
                            rule="required_field",
                            table=table_name,
                            row_id=row_id,
                            field=req,
                            message=f"Required field '{req}' is missing or empty",
                        )
                    )

            # Type checks
            for fld, expected_type in tcfg.get("types", {}).items():
                found, val = get_nested(row, fld)
                if found and val is not None and val != "":
                    if not _check_type(val, expected_type):
                        findings.append(
                            Finding(
                                severity="ERROR",
                                rule="type_check",
                                table=table_name,
                                row_id=row_id,
                                field=fld,
                                message=f"Expected {expected_type}, got {type(val).__name__} ({val!r})",
                            )
                        )

            # Numeric bounds (catches negative HP, zero-speed division-by-zero traps, >100% crit, etc.)
            for fld, bounds in tcfg.get("ranges", {}).items():
                found, val = get_nested(row, fld)
                if not found or val is None or val == "":
                    continue
                if not _check_type(val, "number"):
                    findings.append(
                        Finding(
                            severity="ERROR",
                            rule="range_check",
                            table=table_name,
                            row_id=row_id,
                            field=fld,
                            message=f"Non-numeric value {val!r} for bounded field '{fld}'",
                        )
                    )
                    continue
                num = float(val)
                if "min" in bounds and num < float(bounds["min"]):
                    findings.append(
                        Finding(
                            severity="ERROR",
                            rule="range_check",
                            table=table_name,
                            row_id=row_id,
                            field=fld,
                            message=f"Value {num} < min {bounds['min']}",
                        )
                    )
                if "max" in bounds and num > float(bounds["max"]):
                    findings.append(
                        Finding(
                            severity="ERROR",
                            rule="range_check",
                            table=table_name,
                            row_id=row_id,
                            field=fld,
                            message=f"Value {num} > max {bounds['max']}",
                        )
                    )
                if "gt" in bounds and num <= float(bounds["gt"]):
                    findings.append(
                        Finding(
                            severity="ERROR",
                            rule="range_check",
                            table=table_name,
                            row_id=row_id,
                            field=fld,
                            message=f"Value {num} must be strictly > {bounds['gt']}",
                        )
                    )
                if "lt" in bounds and num >= float(bounds["lt"]):
                    findings.append(
                        Finding(
                            severity="ERROR",
                            rule="range_check",
                            table=table_name,
                            row_id=row_id,
                            field=fld,
                            message=f"Value {num} must be strictly < {bounds['lt']}",
                        )
                    )

            # Enum checks (supports scalar or list of enums)
            for fld, allowed in tcfg.get("enums", {}).items():
                found, val = get_nested(row, fld)
                if not found or val is None or val == "":
                    continue
                allowed_set = set(allowed)
                values_to_check = val if isinstance(val, list) else [val]
                for item in values_to_check:
                    if item not in allowed_set:
                        findings.append(
                            Finding(
                                severity="ERROR",
                                rule="enum_check",
                                table=table_name,
                                row_id=row_id,
                                field=fld,
                                message=f"Invalid enum value {item!r}; allowed: {sorted(allowed_set)}",
                            )
                        )

            # Foreign-key referential integrity
            for fk in tcfg.get("foreign_keys", []):
                fld = fk["field"]
                ref_table = fk["ref_table"]
                mode = fk.get("mode", "scalar")
                optional = fk.get("optional", True)
                found, val = get_nested(row, fld)
                if not found or val is None or val == "":
                    if not optional:
                        findings.append(
                            Finding(
                                severity="ERROR",
                                rule="foreign_key",
                                table=table_name,
                                row_id=row_id,
                                field=fld,
                                message=f"Required foreign key '{fld}' -> '{ref_table}' is missing",
                            )
                        )
                    continue

                if ref_table not in id_index:
                    findings.append(
                        Finding(
                            severity="ERROR",
                            rule="foreign_key",
                            table=table_name,
                            row_id=row_id,
                            field=fld,
                            message=f"Referenced table '{ref_table}' is not defined in rules",
                        )
                    )
                    continue

                refs: list[str] = []
                if mode == "list" and isinstance(val, list):
                    refs = [str(x) for x in val]
                elif mode == "dict_values" and isinstance(val, dict):
                    refs = [str(x) for x in val.values()]
                else:
                    refs = [str(val)]

                valid_ids = id_index[ref_table]
                for ref_id in refs:
                    if ref_id not in valid_ids:
                        findings.append(
                            Finding(
                                severity="ERROR",
                                rule="foreign_key",
                                table=table_name,
                                row_id=row_id,
                                field=fld,
                                message=f"Broken reference '{ref_id}' not found in table '{ref_table}'",
                            )
                        )

            # Asset path existence checks
            asset_root = (root_dir / tcfg.get("asset_base_dir", ".")).resolve()
            for fld in tcfg.get("asset_paths", []):
                found, val = get_nested(row, fld)
                if not found or not isinstance(val, str) or val.strip() == "":
                    continue
                target = (asset_root / val).resolve()
                if not target.exists() or target.stat().st_size == 0:
                    findings.append(
                        Finding(
                            severity="ERROR",
                            rule="asset_exists",
                            table=table_name,
                            row_id=row_id,
                            field=fld,
                            message=f"Referenced asset missing or empty: '{val}'",
                        )
                    )

            # Conditional semantic rules (e.g., enemy attack skills must target opponent_*)
            for crule in tcfg.get("conditional_rules", []):
                when_map = crule.get("when", {})
                assert_map = crule.get("assert", {})
                matched = all(
                    _eval_predicate(*get_nested(row, k)[::-1], pred)
                    for k, pred in when_map.items()
                )
                if not matched:
                    continue
                for k, pred in assert_map.items():
                    exists, val = get_nested(row, k)
                    if not _eval_predicate(val, exists, pred):
                        findings.append(
                            Finding(
                                severity=crule.get("severity", "ERROR"),
                                rule=f"semantic:{crule.get('name', 'unnamed')}",
                                table=table_name,
                                row_id=row_id,
                                field=k,
                                message=crule.get(
                                    "message",
                                    f"Conditional rule '{crule.get('name')}' violated on field '{k}' (value={val!r})",
                                ),
                            )
                        )

        # Group probability / weight sum checks (e.g., loot/gacha drop tables summing to 1.0)
        for gcheck in tcfg.get("group_sum_checks", []):
            group_by = gcheck["group_by"]
            sum_field = gcheck["sum_field"]
            expected_sum = float(gcheck["expected_sum"])
            tolerance = float(gcheck.get("tolerance", 1e-4))
            severity = gcheck.get("severity", "ERROR")
            buckets: dict[str, float] = defaultdict(float)

            for row in rows:
                ok_g, gval = get_nested(row, group_by)
                ok_s, sval = get_nested(row, sum_field)
                if ok_g and ok_s and _check_type(sval, "number"):
                    buckets[str(gval)] += float(sval)

            for gkey, total in sorted(buckets.items()):
                if abs(total - expected_sum) > tolerance:
                    findings.append(
                        Finding(
                            severity=severity,
                            rule="group_sum",
                            table=table_name,
                            row_id=f"{group_by}={gkey}",
                            field=sum_field,
                            message=f"Group '{gkey}' sum of '{sum_field}' is {total:.6f}, expected {expected_sum:.6f} (±{tolerance})",
                        )
                    )

    return LintReport(
        project_name=project_name,
        tables_checked=len(tables_cfg),
        rows_checked=total_rows,
        findings=findings,
    )
