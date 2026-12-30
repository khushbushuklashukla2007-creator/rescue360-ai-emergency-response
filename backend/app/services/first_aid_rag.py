"""Grounded first-aid retrieval service reading strictly from /docs/first_aid."""

import re
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.models.support import FirstAidSource

# Resolve /home/antigravity/rescue360/docs/first_aid relative to this file
FIRST_AID_DIR = Path(__file__).resolve().parents[3] / "docs" / "first_aid"

URGENT_SIGNAL_TERMS = (
    "not breathing",
    "unresponsive",
    "unconscious",
    "chest pain",
    "cardiac",
    "heavy bleeding",
    "spurting",
    "choking",
    "smoke",
    "fire",
    "explosion",
    "collapsed",
)

STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "what", "should",
    "how", "does", "have", "someone", "person", "help", "need", "please",
    "into", "about", "they", "them", "when", "then", "also", "very", "just",
}


@dataclass
class FirstAidSection:
    doc_id: str
    title: str
    publisher: str
    version: str
    document_ref: str
    keywords: set[str]
    section_title: str
    body: str


@dataclass
class FirstAidAnswer:
    found: bool
    urgent_call_112: bool
    answer: str
    disclaimer: str
    citations: list[dict[str, str]]


def _parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    if not text.startswith("---"):
        return {}, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return {}, text
    meta: dict[str, str] = {}
    for line in parts[1].splitlines():
        if ":" in line:
            key, val = line.split(":", 1)
            meta[key.strip().lower()] = val.strip()
    return meta, parts[2].strip()


def load_approved_sections() -> list[FirstAidSection]:
    """Load and parse all approved versioned markdown guides in /docs/first_aid."""
    sections: list[FirstAidSection] = []
    if not FIRST_AID_DIR.exists():
        return sections

    for path in sorted(FIRST_AID_DIR.glob("*.md")):
        if path.name.upper() == "README.MD":
            continue
        raw = path.read_text(encoding="utf-8")
        meta, body = _parse_frontmatter(raw)
        if not meta.get("title") or not meta.get("version"):
            continue
        keywords = {
            k.strip().lower()
            for k in meta.get("keywords", "").split(",")
            if k.strip()
        }
        chunks = re.split(r"(?m)^##\s+", body)
        for chunk in chunks[1:]:
            lines = chunk.splitlines()
            sec_title = lines[0].strip()
            sec_body = "\n".join(lines[1:]).strip()
            if sec_body:
                sections.append(
                    FirstAidSection(
                        doc_id=meta.get("id", path.stem.upper()),
                        title=meta["title"],
                        publisher=meta.get("publisher", "RESCUE360 Approved Reference"),
                        version=meta["version"],
                        document_ref=f"/docs/first_aid/{path.name}",
                        keywords=keywords,
                        section_title=sec_title,
                        body=sec_body,
                    )
                )
    return sections


def sync_first_aid_sources_to_db(db: Session) -> int:
    """Register all approved /docs/first_aid documents into first_aid_sources table."""
    if not FIRST_AID_DIR.exists():
        return 0
    synced = 0
    for path in sorted(FIRST_AID_DIR.glob("*.md")):
        if path.name.upper() == "README.MD":
            continue
        raw = path.read_text(encoding="utf-8")
        meta, _ = _parse_frontmatter(raw)
        if not meta.get("title") or not meta.get("version"):
            continue
        doc_ref = f"/docs/first_aid/{path.name}"
        existing = (
            db.query(FirstAidSource)
            .filter(FirstAidSource.document_ref == doc_ref, FirstAidSource.version == meta["version"])
            .first()
        )
        if existing is None:
            db.add(
                FirstAidSource(
                    title=meta["title"],
                    publisher=meta.get("publisher", "RESCUE360 Approved Reference"),
                    document_ref=doc_ref,
                    version=meta["version"],
                    is_approved=True,
                    reviewed_at=utc_now(),
                )
            )
            synced += 1
    if synced:
        db.commit()
    return synced


def _tokenize(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", text.lower())
    return {w for w in words if len(w) > 2 and w not in STOP_WORDS}


def retrieve_first_aid_guidance(question: str) -> FirstAidAnswer:
    """Answer strictly from approved /docs/first_aid sections with source citations."""
    q_lower = question.lower().strip()
    urgent = any(term in q_lower for term in URGENT_SIGNAL_TERMS)
    disclaimer = (
        "Grounded reference information only — does not diagnose, prescribe, or replace "
        "professional medical care. Call 112 immediately for life-threatening emergencies."
    )

    sections = load_approved_sections()
    q_tokens = _tokenize(q_lower)

    scored: list[tuple[int, FirstAidSection]] = []
    for sec in sections:
        score = 0
        # Strong weight for curated document keywords
        for kw in sec.keywords:
            if kw in q_lower:
                score += 6
            elif kw.split()[0] in q_tokens and len(kw.split()[0]) > 3:
                score += 3
        # Overlap with section heading & body
        title_tokens = _tokenize(sec.title + " " + sec.section_title)
        body_tokens = _tokenize(sec.body)
        score += 3 * len(q_tokens & title_tokens)
        score += 1 * len(q_tokens & body_tokens)
        if score >= 5:
            scored.append((score, sec))

    if not scored:
        return FirstAidAnswer(
            found=False,
            urgent_call_112=True,
            answer=(
                "Verified guidance for this question is not available in the approved "
                "RESCUE360 first-aid library. Please do not guess medical steps — call 112 "
                "immediately for trained emergency guidance."
            ),
            disclaimer=disclaimer,
            citations=[],
        )

    scored.sort(key=lambda item: item[0], reverse=True)
    top_doc_ref = scored[0][1].document_ref
    selected = [sec for _, sec in scored if sec.document_ref == top_doc_ref][:3]
    if len(selected) < 2 and len(scored) > 1:
        selected.append(scored[1][1])

    answer_blocks = []
    citations = []
    for sec in selected:
        answer_blocks.append(f"**{sec.section_title}**\n{sec.body}")
        citations.append(
            {
                "doc_id": sec.doc_id,
                "title": sec.title,
                "version": sec.version,
                "section": sec.section_title,
                "reference": sec.document_ref,
                "publisher": sec.publisher,
            }
        )

    lead = (
        "URGENT: Call 112 immediately if not already connected.\n\n"
        if urgent
        else "From RESCUE360 approved first-aid sources:\n\n"
    )
    return FirstAidAnswer(
        found=True,
        urgent_call_112=urgent,
        answer=lead + "\n\n".join(answer_blocks),
        disclaimer=disclaimer,
        citations=citations,
    )
