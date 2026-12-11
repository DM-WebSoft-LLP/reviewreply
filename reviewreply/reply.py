"""Reply drafting: turn a review + its analysis into an on-brand reply.

Templates are tone-matched to the business's ``brand_voice`` (friendly /
professional / warm) and follow the rules that keep a public reply safe:

* positive  -> thank by name, reference a specific thing they liked, invite back
* neutral   -> thank, acknowledge the mixed feedback, offer to do better
* negative  -> genuine empathy, no admission of legal fault, take it offline
* escalated -> a short, safe holding reply + a clear "human review required" note

Pure stdlib. No model call is required to produce a solid draft.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from reviewreply.classify import THEME_APOLOGY, THEME_NOUNS
from reviewreply.review import Review, ReviewAnalysis

VALID_VOICES = ("friendly", "professional", "warm")


@dataclass
class ReplyDraft:
    """A drafted reply plus the metadata a human needs to decide on it."""

    text: str
    tone: str = "warm"
    sentiment: str = "neutral"
    needs_human: bool = False
    human_note: str = ""
    themes_referenced: List[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "tone": self.tone,
            "sentiment": self.sentiment,
            "needs_human": self.needs_human,
            "human_note": self.human_note,
            "themes_referenced": list(self.themes_referenced),
        }


# ---------------------------------------------------------------------------
# Tone-matched phrase banks
# ---------------------------------------------------------------------------
_POSITIVE_OPENERS = {
    "friendly": "Thanks so much, {name} — this totally made our day!",
    "professional": "Thank you for taking the time to share this, {name}.",
    "warm": "Thank you so much, {name}! It genuinely warmed our hearts to read this.",
}
_POSITIVE_BODY = {
    "friendly": "We're so happy you enjoyed {themes}.",
    "professional": "We're delighted to hear that {themes} met your expectations.",
    "warm": "We're so glad {themes} made your visit a good one.",
}
_POSITIVE_CLOSERS = {
    "friendly": "Can't wait to see you again at {business}!",
    "professional": "We look forward to welcoming you back to {business}.",
    "warm": "We can't wait to welcome you back to {business}.",
}

_NEUTRAL_OPENERS = {
    "friendly": "Thanks for the honest feedback, {name}!",
    "professional": "Thank you for your feedback, {name}.",
    "warm": "Thank you for taking the time to share this, {name}.",
}
_NEUTRAL_BODY = {
    "friendly": "Sounds like we got some things right and have room to grow on others — that's really useful to know.",
    "professional": "We appreciate you noting both what worked and what could be better; that is exactly how we improve.",
    "warm": "We're glad some of it landed well, and we're taking the rest to heart so your next visit is even better.",
}
_NEUTRAL_CLOSERS = {
    "friendly": "If there's anything we can do better, drop us a line at {contact} — we'd love to hear it.",
    "professional": "If you would like to share more, please contact us at {contact}.",
    "warm": "We'd love the chance to do better next time — feel free to reach us at {contact}.",
}

_NEGATIVE_OPENERS = {
    "friendly": "Hi {name}, we're really sorry to hear this — that's not the experience we want anyone to have.",
    "professional": "Dear {name}, thank you for letting us know, and we are sorry your experience fell short.",
    "warm": "Hi {name}, I'm genuinely sorry to hear about your experience — this isn't the standard we hold ourselves to.",
}
_NEGATIVE_MAKE_IT_RIGHT = {
    "friendly": "We'd really like to put this right. Could you reach out to us at {contact} so we can sort it out directly?",
    "professional": "We would welcome the opportunity to make this right. Please contact us at {contact} so we can look into it.",
    "warm": "I'd like to understand what happened and make it right. Could you reach out to me directly at {contact}?",
}
_NEGATIVE_CLOSERS = {
    "friendly": "Thanks for giving us the chance to fix it.",
    "professional": "Thank you for bringing this to our attention.",
    "warm": "Thank you for giving us the chance to put things right.",
}

# A short, safe holding reply for reviews that must go to a human. It never
# admits fault, never engages with specifics, and always moves the conversation
# offline.
_HOLDING_REPLY = {
    "friendly": (
        "Hi {name}, thank you for reaching out, and we're very sorry to hear this. "
        "We take concerns like this extremely seriously. Please contact us "
        "directly at {contact} so the right person can look into it straight away."
    ),
    "professional": (
        "Dear {name}, thank you for contacting us. We take matters of this nature "
        "very seriously and would like to address it properly. Please reach us at "
        "{contact} so a member of our management team can assist you directly."
    ),
    "warm": (
        "Hi {name}, thank you for reaching out, and I'm very sorry to hear about "
        "this. We take concerns like this extremely seriously. Please contact me "
        "directly at {contact} so we can look into it properly right away."
    ),
}


def _voice(config: dict) -> str:
    voice = str(config.get("brand_voice", "warm")).lower()
    return voice if voice in VALID_VOICES else "warm"


def _signature(signer: str) -> str:
    return f"\n\n— {signer}" if signer else ""


def _theme_reference(analysis: ReviewAnalysis, skip=("staff",)) -> (str, List[str]):
    """Pick up to two concrete themes to reference, as a joined noun phrase."""
    picked = [t for t in analysis.themes if t not in skip and t in THEME_NOUNS][:2]
    if not picked:
        return "your visit", []
    nouns = [THEME_NOUNS[t] for t in picked]
    if len(nouns) == 1:
        return nouns[0], picked
    return f"{nouns[0]} and {nouns[1]}", picked


def _problem_sentences(analysis: ReviewAnalysis) -> str:
    """Empathetic acknowledgements for the problem themes in a bad review."""
    sentences = [THEME_APOLOGY[t] for t in analysis.themes if t in THEME_APOLOGY]
    return " ".join(sentences[:2])


def _scrub(text: str, do_not_say: Optional[List[str]]) -> str:
    """Final safety net: a draft should never contain a banned phrase."""
    for phrase in do_not_say or []:
        if phrase and phrase.lower() in text.lower():
            # Defensive only — the templates are written to avoid these. If one
            # slips in (e.g. via a theme name), neutralise it rather than post it.
            return text.replace(phrase, "").replace(phrase.lower(), "")
    return text


def build_reply(
    review: Review,
    analysis: ReviewAnalysis,
    config: Optional[dict] = None,
) -> ReplyDraft:
    """Build a tone-matched reply draft for a review."""
    config = config or {}
    voice = _voice(config)
    name = review.display_author()
    business = config.get("business_name", review.business or "us")
    contact = config.get("contact", "us")
    signer = config.get("signer", "")
    sig = _signature(signer)

    # Escalated reviews get a safe holding reply and a human-review note.
    if analysis.needs_human:
        text = _HOLDING_REPLY[voice].format(name=name, contact=contact) + sig
        note = (
            f"HUMAN REVIEW REQUIRED — {analysis.escalation_reason}. "
            "Do not auto-post. A manager or owner must review this personally "
            "before any public reply; the draft above is a safe holding response only."
        )
        return ReplyDraft(
            text=_scrub(text, config.get("do_not_say")),
            tone=voice,
            sentiment=analysis.sentiment,
            needs_human=True,
            human_note=note,
            themes_referenced=[],
        )

    if analysis.sentiment == "positive":
        ref, picked = _theme_reference(analysis)
        parts = [_POSITIVE_OPENERS[voice].format(name=name)]
        if analysis.mentions_staff_name:
            parts.append(f"{analysis.mentions_staff_name} will be so happy to hear this.")
        parts.append(_POSITIVE_BODY[voice].format(themes=ref))
        parts.append(_POSITIVE_CLOSERS[voice].format(business=business))
        text = " ".join(parts) + sig
        return ReplyDraft(
            text=_scrub(text, config.get("do_not_say")),
            tone=voice, sentiment="positive", themes_referenced=picked,
        )

    if analysis.sentiment == "neutral":
        text = " ".join([
            _NEUTRAL_OPENERS[voice].format(name=name),
            _NEUTRAL_BODY[voice],
            _NEUTRAL_CLOSERS[voice].format(contact=contact),
        ]) + sig
        return ReplyDraft(
            text=_scrub(text, config.get("do_not_say")),
            tone=voice, sentiment="neutral",
            themes_referenced=analysis.themes[:2],
        )

    # negative (not escalated)
    ref_sentence = _problem_sentences(analysis)
    parts = [_NEGATIVE_OPENERS[voice].format(name=name)]
    if ref_sentence:
        parts.append(ref_sentence)
    parts.append(_NEGATIVE_MAKE_IT_RIGHT[voice].format(contact=contact))
    parts.append(_NEGATIVE_CLOSERS[voice])
    text = " ".join(parts) + sig
    return ReplyDraft(
        text=_scrub(text, config.get("do_not_say")),
        tone=voice, sentiment="negative",
        themes_referenced=[t for t in analysis.themes if t in THEME_APOLOGY][:2],
    )
