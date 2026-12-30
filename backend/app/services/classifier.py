"""Transparent rule-based emergency classification engine (no silent Critical downgrade)."""

from dataclasses import dataclass

from app.models.common import EmergencyCategory, PriorityLevel

MODEL_VERSION = "rules-v1.0.0"

PRIORITY_RANK = {
    PriorityLevel.LOW: 1,
    PriorityLevel.MEDIUM: 2,
    PriorityLevel.HIGH: 3,
    PriorityLevel.CRITICAL: 4,
}

CATEGORY_KEYWORDS: dict[EmergencyCategory, tuple[str, ...]] = {
    EmergencyCategory.CARDIAC: (
        "cardiac",
        "heart",
        "chest pain",
        "cpr",
        "pulse",
        "arrest",
        "collapsed",
        "unresponsive",
    ),
    EmergencyCategory.FIRE: (
        "fire",
        "flame",
        "burning",
        "smoke",
        "gas leak",
        "explosion",
        "blast",
    ),
    EmergencyCategory.ROAD_ACCIDENT: (
        "accident",
        "crash",
        "collision",
        "highway",
        "bike",
        "car",
        "truck",
        "hit and run",
        "overturned",
    ),
    EmergencyCategory.MEDICAL: (
        "bleeding",
        "blood",
        "choking",
        "breathing",
        "burn",
        "scald",
        "faint",
        "seizure",
        "fracture",
        "stroke",
        "injury",
        "asthma",
    ),
    EmergencyCategory.PERSONAL_SAFETY: (
        "attack",
        "stalking",
        "threat",
        "assault",
        "harass",
        "kidnap",
        "unsafe",
        "danger",
        "weapon",
        "followed",
    ),
    EmergencyCategory.NATURAL_DISASTER: (
        "flood",
        "earthquake",
        "landslide",
        "cyclone",
        "storm",
        "trapped",
        "building collapse",
    ),
}

CRITICAL_TERMS = (
    "not breathing",
    "unresponsive",
    "unconscious",
    "cardiac arrest",
    "heart attack",
    "heavy bleeding",
    "severe bleeding",
    "spurting",
    "trapped",
    "explosion",
    "weapon",
    "smoke inhalation",
    "choking",
    "collapsed",
    "dying",
)

HIGH_TERMS = (
    "chest pain",
    "fire",
    "crash",
    "accident",
    "burn",
    "fracture",
    "bleeding",
    "assault",
    "threat",
    "flood",
    "earthquake",
    "gas leak",
)


@dataclass(frozen=True)
class ClassificationResult:
    predicted_category: EmergencyCategory
    predicted_priority: PriorityLevel
    confidence: float
    explanation: str
    model_version: str
    needs_human_review: bool


def classify_emergency(
    description: str | None,
    selected_category: EmergencyCategory | None = None,
) -> ClassificationResult:
    """Classify an emergency transparently using deterministic rules."""
    text = (description or "").lower().strip()
    scores: dict[EmergencyCategory, list[str]] = {}

    for category, keywords in CATEGORY_KEYWORDS.items():
        hits = [kw for kw in keywords if kw in text]
        if hits:
            scores[category] = hits

    if scores:
        best_category = max(scores, key=lambda c: len(scores[c]))
        best_hits = scores[best_category]
        if selected_category and selected_category != EmergencyCategory.OTHER and selected_category != best_category:
            # Ambiguous mismatch between selected category and text -> flag for human review
            confidence = min(0.68, 0.45 + 0.08 * len(best_hits))
            needs_review = True
            reason_prefix = (
                f"Text matched {best_category.value} ({', '.join(best_hits[:4])}), "
                f"which differs from selected category {selected_category.value}. "
            )
            predicted_category = selected_category
        else:
            confidence = min(0.95, 0.62 + 0.09 * len(best_hits))
            needs_review = confidence < 0.72
            predicted_category = best_category
            reason_prefix = f"Matched {best_category.value} indicators: {', '.join(best_hits[:4])}. "
    else:
        predicted_category = selected_category or EmergencyCategory.OTHER
        confidence = 0.55 if selected_category and selected_category != EmergencyCategory.OTHER else 0.35
        needs_review = True
        reason_prefix = (
            f"No strong keyword signal in description; defaulted to {predicted_category.value}. "
        )

    critical_hits = [term for term in CRITICAL_TERMS if term in text]
    high_hits = [term for term in HIGH_TERMS if term in text]

    if critical_hits or predicted_category == EmergencyCategory.CARDIAC:
        priority = PriorityLevel.CRITICAL
        if critical_hits:
            p_reason = f"Escalated to Critical due to urgent terms: {', '.join(critical_hits[:3])}."
        else:
            p_reason = "Cardiac emergencies default to Critical priority."
    elif high_hits or predicted_category in {
        EmergencyCategory.FIRE,
        EmergencyCategory.ROAD_ACCIDENT,
        EmergencyCategory.PERSONAL_SAFETY,
        EmergencyCategory.NATURAL_DISASTER,
    }:
        priority = PriorityLevel.HIGH
        p_reason = (
            f"Assigned High priority based on category ({predicted_category.value})"
            + (f" and terms: {', '.join(high_hits[:3])}." if high_hits else ".")
        )
    elif predicted_category == EmergencyCategory.MEDICAL:
        priority = PriorityLevel.MEDIUM
        p_reason = "Medical report without critical indicators; suggested Medium pending human triage."
    else:
        priority = PriorityLevel.MEDIUM
        p_reason = "Insufficient details to assign Low safely; suggested Medium for human review."

    return ClassificationResult(
        predicted_category=predicted_category,
        predicted_priority=priority,
        confidence=round(confidence, 2),
        explanation=reason_prefix + p_reason,
        model_version=MODEL_VERSION,
        needs_human_review=needs_review,
    )


def enforce_no_downgrade(
    existing_priority: PriorityLevel,
    suggested_priority: PriorityLevel,
    locked_by_human: bool,
) -> PriorityLevel:
    """AI must never silently downgrade a Critical or human-locked priority."""
    if existing_priority == PriorityLevel.CRITICAL or locked_by_human:
        return existing_priority
    if PRIORITY_RANK[suggested_priority] > PRIORITY_RANK[existing_priority]:
        return suggested_priority
    return existing_priority
