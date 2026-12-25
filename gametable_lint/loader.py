"""Load JSON and CSV game config tables into uniform row dictionaries."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any


def get_nested(obj: Any, dotted_path: str) -> tuple[bool, Any]:
    """Traverse a dotted key path (e.g. 'apply_buff.buff_id') safely."""
    cur = obj
    for part in dotted_path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return False, None
    return True, cur


def _coerce_csv_value(raw: str) -> Any:
    text = raw.strip()
    if text == "":
        return ""
    low = text.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    try:
        if "." in text or "e" in low:
            return float(text)
        return int(text)
    except ValueError:
        pass
    if (text.startswith("[") and text.endswith("]")) or (text.startswith("{") and text.endswith("}")):
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return text
    return text


def load_table(table_cfg: dict[str, Any], base_dir: Path) -> list[dict[str, Any]]:
    """
    Load a table defined in rules config.

    Supported formats:
      - json (root list, nested list via `record_path`, or dict-of-dicts via `as_dict_values: true`)
      - csv (header row -> list of dicts with basic scalar/JSON coercion)
    """
    file_path = (base_dir / table_cfg["file"]).resolve()
    if not file_path.exists():
        raise FileNotFoundError(f"Table file not found: {file_path}")

    fmt = table_cfg.get("format") or file_path.suffix.lstrip(".").lower()

    if fmt == "csv":
        rows: list[dict[str, Any]] = []
        with file_path.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for idx, row in enumerate(reader, start=2):
                parsed = {k: _coerce_csv_value(v or "") for k, v in row.items() if k is not None}
                parsed.setdefault("_row_index", idx)
                rows.append(parsed)
        return rows

    if fmt == "json":
        data = json.loads(file_path.read_text(encoding="utf-8"))
        record_path = table_cfg.get("record_path")
        if record_path:
            found, data = get_nested(data, record_path)
            if not found:
                raise KeyError(f"record_path '{record_path}' not found in {file_path.name}")

        if isinstance(data, list):
            result = []
            for idx, item in enumerate(data):
                if not isinstance(item, dict):
                    raise TypeError(f"Row {idx} in {file_path.name} is not an object")
                copy = dict(item)
                copy.setdefault("_row_index", idx)
                result.append(copy)
            return result

        if isinstance(data, dict):
            key_field = table_cfg.get("id_field", "id")
            result = []
            for k, v in data.items():
                if isinstance(v, dict):
                    copy = dict(v)
                    copy.setdefault(key_field, k)
                    copy.setdefault("_row_index", k)
                    result.append(copy)
                else:
                    result.append({key_field: k, "value": v, "_row_index": k})
            return result

        raise TypeError(f"Unsupported JSON root type in {file_path.name}: {type(data).__name__}")

    raise ValueError(f"Unsupported table format '{fmt}' for {file_path.name}")
