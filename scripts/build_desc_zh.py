#!/usr/bin/env python3
"""Merge the reviewed non-official Chinese description translations into the wiki data.

Source of truth: ``data/wiki/desc-zh-source.json``

    {
      "schemaVersion": 1,
      "note": "...",
      "allowedLatin": ["MVP", "T6", ...],
      "texts": { "<exact official English desc>": {"zhS": "...", "zhT": "..."} },
      "overrides": { "equipment:13002": {"zhS": "...", "zhT": "..."} }
    }

Every wiki record with a non-empty official ``desc`` receives two extra fields:

* ``descZhS`` - Simplified Chinese translation (non-official, site-authored)
* ``descZh``  - Traditional Chinese translation (converted from zhS)

The official ``desc`` / ``descS`` fields are never modified.  Records without an
official description keep no translation fields.  A missing translation is
reported as a statistic and does not break the build; ``--check`` / ``--strict``
turn those problems into a non-zero exit code for release gates.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIKI_DIR = ROOT / "data" / "wiki"
SOURCE_NAME = "desc-zh-source.json"
CATS = ("equipment", "items", "cards")

CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
LATIN_RUN_RE = re.compile(r"[A-Za-z]{3,}")


class SourceError(ValueError):
    """Raised when the translation source file is malformed."""


def write_json(path: Path, obj, compact: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if compact:
        text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    else:
        text = json.dumps(obj, ensure_ascii=False, indent=2)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def load_source(path: Path | None = None) -> dict:
    path = path or (WIKI_DIR / SOURCE_NAME)
    if not path.is_file():
        raise SourceError(f"missing translation source: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise SourceError(f"{path} is not valid UTF-8 JSON: {exc}") from exc
    if not isinstance(data, dict) or data.get("schemaVersion") != 1:
        raise SourceError("desc-zh-source.json must have schemaVersion 1")
    texts = data.get("texts")
    if not isinstance(texts, dict) or not texts:
        raise SourceError("desc-zh-source.json must contain a non-empty texts object")
    overrides = data.get("overrides", {})
    if not isinstance(overrides, dict):
        raise SourceError("overrides must be an object keyed by cat:id")
    allowed = data.get("allowedLatin", [])
    if not isinstance(allowed, list) or not all(isinstance(x, str) and x for x in allowed):
        raise SourceError("allowedLatin must be a list of non-empty strings")
    for bucket_name, bucket in (("texts", texts), ("overrides", overrides)):
        for key, value in bucket.items():
            if not isinstance(key, str) or not key.strip():
                raise SourceError(f"{bucket_name} has an empty key")
            if not isinstance(value, dict):
                raise SourceError(f"{bucket_name}[{key!r}] must be an object")
            for field in ("zhS", "zhT"):
                val = value.get(field)
                if not isinstance(val, str) or not val.strip():
                    raise SourceError(f"{bucket_name}[{key!r}].{field} must be a non-empty string")
    return data


def _official_en_names(records: dict[str, list[dict]]) -> list[str]:
    names: set[str] = set()
    for rows in records.values():
        for row in rows:
            en = (row.get("en") or "").strip()
            if en and re.search(r"[A-Za-z]", en):
                names.add(en)
    # longest first so multi-word names are removed before their parts
    return sorted(names, key=len, reverse=True)


def _phrase_pattern(phrases: list[str]):
    ordered = sorted({p for p in phrases if p}, key=len, reverse=True)
    if not ordered:
        return None
    return re.compile("|".join(re.escape(p) for p in ordered), flags=re.I)


_PHRASE_CACHE: dict[tuple[str, ...], object] = {}


def latin_residue(text: str, allowed_phrases: list[str], allowed_tokens: list[str]) -> list[str]:
    """Return Latin words left after removing official names and allowed tokens."""
    cleaned = text
    if allowed_phrases:
        cache_key = tuple(allowed_phrases)
        pattern = _PHRASE_CACHE.get(cache_key)
        if pattern is None:
            pattern = _phrase_pattern(allowed_phrases)
            _PHRASE_CACHE.clear()
            _PHRASE_CACHE[cache_key] = pattern
        if pattern is not None:
            cleaned = pattern.sub(" ", cleaned)
    for token in allowed_tokens:
        cleaned = re.sub(rf"(?<![A-Za-z]){re.escape(token)}(?![A-Za-z])", " ", cleaned, flags=re.I)
    return LATIN_RUN_RE.findall(cleaned)


def validate_entry(key: str, english: str, value: dict, allowed_phrases: list[str], allowed_tokens: list[str]) -> list[str]:
    problems: list[str] = []
    en_lines = english.split("\n")
    for field in ("zhS", "zhT"):
        zh = value.get(field) or ""
        if not CJK_RE.search(zh):
            problems.append(f"{key}: {field} has no Chinese characters")
        zh_lines = zh.split("\n")
        if len(zh_lines) != len(en_lines):
            problems.append(
                f"{key}: {field} line count {len(zh_lines)} != source line count {len(en_lines)}"
            )
        residue = latin_residue(zh, allowed_phrases, allowed_tokens)
        if residue:
            problems.append(f"{key}: {field} leaves Latin text {sorted(set(residue))[:8]}")
    return problems


def resolve(record: dict, cat: str, source: dict) -> tuple[str, str] | None:
    overrides = source.get("overrides") or {}
    key = f"{cat}:{record.get('id')}"
    value = overrides.get(key)
    if value is None:
        desc = (record.get("desc") or "").strip()
        if not desc:
            return None
        value = (source.get("texts") or {}).get(desc)
        if value is None:
            value = (source.get("texts") or {}).get(desc.replace("\r\n", "\n"))
    if value is None:
        return None
    return value["zhS"], value["zhT"]


def apply_source_to_records(records: dict[str, list[dict]], source: dict) -> dict:
    """Attach descZhS/descZh to equipment/items/cards records in place."""
    stats = {"cats": {}, "translatedRecords": 0, "missing": []}
    for cat in CATS:
        rows = records.get(cat)
        if rows is None:
            continue
        cat_stats = {"records": len(rows), "withDesc": 0, "translated": 0, "missing": 0}
        for row in rows:
            has_desc = bool((row.get("desc") or "").strip())
            if not has_desc:
                row.pop("descZh", None)
                row.pop("descZhS", None)
                continue
            cat_stats["withDesc"] += 1
            found = resolve(row, cat, source)
            if found is None:
                row.pop("descZh", None)
                row.pop("descZhS", None)
                cat_stats["missing"] += 1
                stats["missing"].append(f"{cat}:{row.get('id')}")
                continue
            zh_s, zh_t = found
            row["descZhS"] = zh_s
            row["descZh"] = zh_t
            cat_stats["translated"] += 1
            stats["translatedRecords"] += 1
        stats["cats"][cat] = cat_stats
    return stats


def load_wiki_records(wiki_dir: Path = WIKI_DIR) -> dict[str, list[dict]]:
    records: dict[str, list[dict]] = {}
    for cat in CATS:
        path = wiki_dir / f"{cat}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        records[cat] = data["items"]
    return records


def save_wiki_records(records: dict[str, list[dict]], wiki_dir: Path = WIKI_DIR) -> None:
    for cat in CATS:
        path = wiki_dir / f"{cat}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["items"] = records[cat]
        data["count"] = len(records[cat])
        write_json(path, data, compact=True)


def check_source(source: dict, records: dict[str, list[dict]]) -> list[str]:
    problems: list[str] = []
    allowed_tokens = list(source.get("allowedLatin") or [])
    allowed_phrases = _official_en_names(records)
    for key, value in (source.get("texts") or {}).items():
        problems.extend(validate_entry(f"texts[{key[:48]!r}]", key, value, allowed_phrases, allowed_tokens))
    for key, value in (source.get("overrides") or {}).items():
        problems.extend(validate_entry(f"overrides[{key}]", key, value, allowed_phrases, allowed_tokens))
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="validate only; never write data files")
    parser.add_argument("--strict", action="store_true", help="fail when any official English description has no translation")
    parser.add_argument("--source", type=Path, default=WIKI_DIR / SOURCE_NAME)
    parser.add_argument("--wiki-dir", type=Path, default=WIKI_DIR)
    args = parser.parse_args(argv)

    try:
        source = load_source(args.source)
    except SourceError as exc:
        print(f"DESC ZH SOURCE ERROR: {exc}", file=sys.stderr)
        return 2

    records = load_wiki_records(args.wiki_dir)
    problems = check_source(source, records)
    if problems:
        print(f"DESC ZH VALIDATION: {len(problems)} problem(s)", file=sys.stderr)
        for line in problems[:40]:
            print(f"  - {line}", file=sys.stderr)
        return 2

    if args.check:
        stats = apply_source_to_records(records, source)
    else:
        stats = apply_source_to_records(records, source)
        save_wiki_records(records, args.wiki_dir)

    summary = " ".join(
        f"{cat}={c['translated']}/{c['withDesc']}" for cat, c in stats["cats"].items()
    )
    print(
        f"DESC ZH {'CHECK' if args.check else 'MERGE'} OK: sourceTexts={len(source['texts'])} "
        f"overrides={len(source.get('overrides') or {})} records={stats['translatedRecords']} {summary} "
        f"missing={len(stats['missing'])}"
    )
    if stats["missing"]:
        print("missing translations (first 20): " + ", ".join(stats["missing"][:20]))
        if args.strict:
            return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
