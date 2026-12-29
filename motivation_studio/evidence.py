"""Load and validate evidence packs used to write real-life story scripts.

The first MVP deliberately requires source notes to be supplied before script
creation. This prevents the script generator from inventing biographical facts
when no research integration has been configured.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .quality import NarrationQualityError, reject_placeholder_evidence


class EvidencePackError(ValueError):
    """Raised when a story evidence pack is incomplete or unsafe to use."""


def _require_text(value: Any, field: str, *, limit: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise EvidencePackError(f"{field} must be a non-empty string")
    value = value.strip()
    if len(value) > limit:
        raise EvidencePackError(f"{field} must be at most {limit} characters")
    return value


def load_evidence_pack(path: str | Path) -> dict[str, Any]:
    """Load a JSON evidence pack and validate every fact/source relationship."""
    evidence_path = Path(path)
    try:
        raw = json.loads(evidence_path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise EvidencePackError(f"Evidence file not found: {evidence_path}") from exc
    except json.JSONDecodeError as exc:
        raise EvidencePackError(
            f"Evidence file is not valid JSON (line {exc.lineno}, column {exc.colno})"
        ) from exc

    if not isinstance(raw, dict):
        raise EvidencePackError("The evidence pack must be a JSON object")

    topic = _require_text(raw.get("topic"), "topic", limit=200)
    person = str(raw.get("person", "")).strip()
    try:
        reject_placeholder_evidence(topic, "topic")
        if person:
            reject_placeholder_evidence(person, "person")
    except NarrationQualityError as exc:
        raise EvidencePackError(str(exc)) from exc
    if len(person) > 200:
        raise EvidencePackError("person must be at most 200 characters")

    raw_sources = raw.get("sources")
    raw_facts = raw.get("facts")
    if not isinstance(raw_sources, list) or not raw_sources:
        raise EvidencePackError("sources must contain at least one source record")
    if not isinstance(raw_facts, list) or not raw_facts:
        raise EvidencePackError("facts must contain at least one sourced fact")
    if len(raw_sources) > 8:
        raise EvidencePackError("Use no more than 8 source records in the first MVP")
    if len(raw_facts) > 8:
        raise EvidencePackError("Use no more than 8 fact records in the first MVP")

    sources: list[dict[str, str]] = []
    source_ids: set[str] = set()
    for index, item in enumerate(raw_sources, start=1):
        if not isinstance(item, dict):
            raise EvidencePackError(f"sources[{index - 1}] must be an object")
        source_id = _require_text(item.get("id"), f"sources[{index - 1}].id", limit=32)
        if source_id in source_ids:
            raise EvidencePackError(f"Duplicate source id: {source_id}")
        title = _require_text(item.get("title"), f"source {source_id} title", limit=240)
        url = _require_text(item.get("url"), f"source {source_id} url", limit=1000)
        publisher_value = str(item.get("publisher", "")).strip()[:120]
        try:
            reject_placeholder_evidence(title, f"source {source_id} title")
            if publisher_value:
                reject_placeholder_evidence(publisher_value, f"source {source_id} publisher")
        except NarrationQualityError as exc:
            raise EvidencePackError(str(exc)) from exc
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise EvidencePackError(f"Source {source_id} must use an http(s) URL")
        source_ids.add(source_id)
        sources.append(
            {
                "id": source_id,
                "title": title,
                "publisher": publisher_value,
                "url": url,
                "published_at": str(item.get("published_at", "")).strip()[:40],
                "accessed_at": str(item.get("accessed_at", "")).strip()[:40],
            }
        )

    facts: list[dict[str, Any]] = []
    fact_ids: set[str] = set()
    total_fact_chars = 0
    for index, item in enumerate(raw_facts, start=1):
        if not isinstance(item, dict):
            raise EvidencePackError(f"facts[{index - 1}] must be an object")
        fact_id = _require_text(item.get("id"), f"facts[{index - 1}].id", limit=32)
        if fact_id in fact_ids:
            raise EvidencePackError(f"Duplicate fact id: {fact_id}")
        fact_text = _require_text(item.get("text"), f"fact {fact_id} text", limit=400)
        try:
            reject_placeholder_evidence(fact_text, f"fact {fact_id} text")
        except NarrationQualityError as exc:
            raise EvidencePackError(str(exc)) from exc
        referenced = item.get("source_ids")
        if not isinstance(referenced, list) or not referenced:
            raise EvidencePackError(f"Fact {fact_id} must reference at least one source id")
        if any(not isinstance(value, str) or not value.strip() for value in referenced):
            raise EvidencePackError(f"Fact {fact_id} source_ids must contain non-empty strings")
        unknown = [value for value in referenced if value not in source_ids]
        if unknown:
            raise EvidencePackError(
                f"Fact {fact_id} references unknown source id(s): {', '.join(unknown)}"
            )
        fact_ids.add(fact_id)
        total_fact_chars += len(fact_text)
        facts.append(
            {
                "id": fact_id,
                "text": fact_text,
                "source_ids": list(dict.fromkeys(referenced)),
            }
        )

    if total_fact_chars > 1400:
        raise EvidencePackError(
            "The combined fact notes exceed 1,400 characters. Keep only the strongest "
            "verified details so the source context fits the first MVP prompt."
        )

    editorial_note = str(raw.get("editorial_note", "")).strip()[:500]
    if editorial_note:
        try:
            reject_placeholder_evidence(editorial_note, "editorial_note")
        except NarrationQualityError as exc:
            raise EvidencePackError(str(exc)) from exc

    return {
        "schema_version": 1,
        "topic": topic,
        "person": person,
        "facts": facts,
        "sources": sources,
        "editorial_note": editorial_note,
    }


def format_evidence_context(pack: dict[str, Any]) -> str:
    """Format compact, source-linked notes for the script-generation prompt."""
    lines = [
        "Use only the evidence below for concrete biographical or historical claims.",
        f"Story topic: {pack['topic']}",
    ]
    if pack.get("person"):
        lines.append(f"Main person: {pack['person']}")

    lines.append("Verified fact notes:")
    for fact in pack["facts"]:
        lines.append(
            f"- [{fact['id']}] {fact['text']} (source IDs: {', '.join(fact['source_ids'])})"
        )

    lines.append("Source records:")
    for source in pack["sources"]:
        publisher = f"; {source['publisher']}" if source.get("publisher") else ""
        lines.append(
            f"- [{source['id']}] {source['title']}{publisher}: {source['url']}"
        )

    if pack.get("editorial_note"):
        lines.append(f"Editorial note: {pack['editorial_note']}")

    context = "\n".join(lines)
    if len(context) > 1550:
        raise EvidencePackError(
            "Formatted source context exceeds the 1,550-character MVP budget. "
            "Shorten the fact notes or source titles; the script instructions also "
            "need space within VideoForge's 2,000-character limit."
        )
    return context
