"""Deterministic review analysis: sentiment, themes, staff names, escalation.

Pure stdlib (regex + keyword tables). No network, no API key. The same logic
powers the demo, the tests, and offline operation, and is always run first by
the optional :class:`~reviewreply.engine.ClaudeEngine` so understanding never
regresses.
"""
from __future__ import annotations

import re
from typing import List, Optional, Tuple

from reviewreply.review import Review, ReviewAnalysis

# ---------------------------------------------------------------------------
# Themes
# ---------------------------------------------------------------------------
# Each theme maps to the regex keywords that signal it. Order here is also the
# priority order used when a reply references "a specific theme".
THEME_KEYWORDS = {
    "staff": [
        r"staff", r"team", r"barista", r"waiter", r"waitress", r"server",
        r"manager", r"employee", r"receptionist", r"host(?:ess)?",
    ],
    "service": [
        r"service", r"served", r"welcom", r"attentive", r"friendly", r"helpful",
        r"polite", r"rude", r"ignored", r"apolog", r"overwhelmed", r"unprofessional",
        r"looked after", r"go(?:es)? the extra mile",
    ],
    "food_and_drink": [
        r"food", r"meal", r"dish", r"drink", r"coffee", r"flat white", r"latte",
        r"breakfast", r"lunch", r"dinner", r"menu", r"taste", r"tasty",
        r"delicious", r"fresh", r"stale", r"cold", r"lukewarm", r"undercooked",
        r"overcooked", r"portion", r"cake", r"pastry",
    ],
    "wait_time": [
        r"wait", r"waited", r"waiting", r"\d+\s*min", r"slow", r"forever",
        r"queue", r"line", r"took (?:so )?long", r"quick", r"fast", r"prompt",
        r"speedy",
    ],
    "cleanliness": [
        r"clean", r"dirty", r"filthy", r"hygien", r"spotless", r"mess",
        r"sticky", r"grubby", r"tidy",
    ],
    "value": [
        r"price", r"pricey", r"expensive", r"overpriced", r"value", r"worth",
        r"cheap", r"affordable", r"rip[\s-]?off", r"charged",
    ],
    "atmosphere": [
        r"atmosphere", r"ambien?ce", r"cozy", r"cosy", r"vibe", r"decor",
        r"music", r"noisy", r"loud", r"comfortable", r"lovely spot", r"setting",
    ],
    "booking": [
        r"booking", r"reservation", r"reserve", r"appointment", r"online order",
        r"website", r"app", r"check[\s-]?in", r"queue online",
    ],
}

# Human-readable noun phrases used when referencing a theme in a reply.
THEME_NOUNS = {
    "staff": "our team",
    "service": "the service",
    "food_and_drink": "the food and drink",
    "wait_time": "how quickly you were looked after",
    "cleanliness": "how clean everything was",
    "value": "the value for money",
    "atmosphere": "the atmosphere",
    "booking": "the booking experience",
}

# What went wrong, phrased as an empathetic acknowledgement for a bad review.
THEME_APOLOGY = {
    "wait_time": "Waiting far longer than you should have is not the experience we want for anyone.",
    "food_and_drink": "Food and drink that doesn't arrive fresh and right is simply not good enough.",
    "service": "Leaving you feeling let down by our service is the last thing we ever want.",
    "staff": "How our team made you feel matters to us, and we clearly fell short here.",
    "cleanliness": "Cleanliness is something we should never get wrong.",
    "value": "You should always feel you got genuine value, and this time you didn't.",
    "atmosphere": "The surroundings should add to your visit, not take away from it.",
    "booking": "Booking with us should be simple and smooth, and here it wasn't.",
}


# ---------------------------------------------------------------------------
# Escalation (serious signals that need a human)
# ---------------------------------------------------------------------------
# Each category: (label, keyword regexes). If any fire, the review is flagged
# for a human and an automated reply is held back.
ESCALATION_RULES = [
    ("injury or illness", [
        r"food poison", r"poison(?:ed|ing)", r"hospital", r"\bill\b", r"sick",
        r"vomit", r"allerg(?:y|ic) reaction", r"anaphyla", r"injur", r"\bhurt\b",
        r"\bburn(?:ed|t)?\b", r"\bwound", r"ambulance", r"\bchok", r"broke (?:my|his|her)",
    ]),
    ("health or safety hazard", [
        r"health code", r"health inspector", r"unsafe", r"\bmould\b", r"\bmold\b",
        r"cockroach", r"\brats?\b", r"\bmice\b", r"infestation", r"contaminat",
        r"gas leak", r"fire hazard", r"glass in", r"hair in",
    ]),
    ("discrimination or harassment", [
        r"racist", r"racism", r"discriminat", r"sexist", r"homophob", r"transphob",
        r"harass", r"assault", r"abusive", r"slur", r"profil(?:ed|ing)",
    ]),
    ("legal action or threat", [
        r"lawyer", r"attorney", r"lawsuit", r"\bsue\b", r"suing", r"legal action",
        r"take (?:you|this) to court", r"trading standards", r"\bfraud\b", r"\bscam\b",
        r"report you to", r"\bpolice\b",
    ]),
]


_POSITIVE_WORDS = [
    r"love", r"loved", r"amazing", r"excellent", r"fantastic", r"great",
    r"wonderful", r"best", r"brilliant", r"perfect", r"delicious", r"friendly",
    r"recommend", r"awesome", r"gem", r"favourite", r"favorite", r"outstanding",
]
_NEGATIVE_WORDS = [
    r"disappoint", r"\bpoor\b", r"terrible", r"awful", r"worst", r"rude",
    r"cold", r"lukewarm", r"slow", r"dirty", r"overpriced", r"\bnever\b.*again",
    r"waste", r"horrible", r"ignored", r"unaccept", r"disgust",
]


def _any(patterns: List[str], low: str) -> bool:
    return any(re.search(p, low) for p in patterns)


def detect_themes(text: str) -> List[str]:
    """Return the themes present in a review, in priority order."""
    low = text.lower()
    found = []
    for theme, patterns in THEME_KEYWORDS.items():
        if _any(patterns, low):
            found.append(theme)
    return found


def detect_staff_name(text: str, staff: Optional[List[str]] = None) -> Optional[str]:
    """Return a staff member's name if the review names one.

    Prefers an exact match against the configured ``staff`` list, then falls
    back to a capitalised name sitting next to a service verb.
    """
    low = text.lower()
    for name in staff or []:
        if re.search(r"\b" + re.escape(name.lower()) + r"\b", low):
            return name
    # Fallback: "<Name> was/served/helped/looked after".
    m = re.search(
        r"\b([A-Z][a-z]+)\s+(?:was|were|served|helped|looked after|greeted|made)\b",
        text,
    )
    if m:
        candidate = m.group(1)
        if candidate.lower() not in ("the", "they", "we", "it", "service", "staff", "food"):
            return candidate
    return None


def detect_escalation(text: str) -> Tuple[bool, str]:
    """Return ``(needs_human, reason)`` for serious signals in a review."""
    low = text.lower()
    reasons = []
    for label, patterns in ESCALATION_RULES:
        if _any(patterns, low):
            reasons.append(label)
    if reasons:
        return True, "; ".join(reasons)
    return False, ""


def classify_sentiment(stars: int, text: str) -> str:
    """Return ``positive`` | ``neutral`` | ``negative``.

    Star rating is the primary signal; the review wording can tip a borderline
    3-star rating one way or the other.
    """
    low = text.lower()
    pos = sum(1 for p in _POSITIVE_WORDS if re.search(p, low))
    neg = sum(1 for p in _NEGATIVE_WORDS if re.search(p, low))

    if stars >= 4:
        return "positive"
    if stars <= 2:
        return "negative"
    # 3 stars: let the wording decide, defaulting to neutral.
    if neg > pos:
        return "negative"
    if pos > neg:
        return "positive"
    return "neutral"


def analyze_review(review: Review, config: Optional[dict] = None) -> ReviewAnalysis:
    """Run the full deterministic analysis for a review."""
    config = config or {}
    needs_human, reason = detect_escalation(review.text)
    sentiment = classify_sentiment(review.stars, review.text)
    # A serious complaint is always treated as negative for tone purposes.
    if needs_human:
        sentiment = "negative"
    return ReviewAnalysis(
        sentiment=sentiment,
        stars=review.stars,
        themes=detect_themes(review.text),
        mentions_staff_name=detect_staff_name(review.text, config.get("staff")),
        needs_human=needs_human,
        escalation_reason=reason,
    )
