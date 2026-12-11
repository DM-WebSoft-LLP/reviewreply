"""Review input model and the structured analysis of a review.

Both are plain stdlib (dataclasses + json) so they work on Python 3.9 with zero
extra dependencies.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import List, Optional


def _clamp_stars(stars: int) -> int:
    try:
        stars = int(stars)
    except (TypeError, ValueError):
        return 3
    return max(1, min(5, stars))


@dataclass
class Review:
    """A single customer review to reply to."""

    text: str
    stars: int = 3  # 1..5
    author: str = ""
    platform: str = "Google"  # Google | Yelp | Facebook | Tripadvisor | ...
    business: str = ""

    def __post_init__(self) -> None:
        self.stars = _clamp_stars(self.stars)
        self.text = (self.text or "").strip()
        self.author = (self.author or "").strip()

    def display_author(self) -> str:
        return self.author or "there"

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "stars": self.stars,
            "author": self.author,
            "platform": self.platform,
            "business": self.business,
        }


@dataclass
class ReviewAnalysis:
    """The structured read of a review the drafting step works from."""

    sentiment: str = "neutral"  # positive | neutral | negative
    stars: int = 3
    themes: List[str] = field(default_factory=list)  # e.g. ["wait_time", "service"]
    mentions_staff_name: Optional[str] = None
    needs_human: bool = False
    escalation_reason: str = ""  # short reason when needs_human is True

    def to_dict(self) -> dict:
        return {
            "sentiment": self.sentiment,
            "stars": self.stars,
            "themes": list(self.themes),
            "mentions_staff_name": self.mentions_staff_name,
            "needs_human": self.needs_human,
            "escalation_reason": self.escalation_reason,
        }

    def to_json(self, indent: Optional[int] = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent)

    def summary(self) -> str:
        """Human-readable multi-line analysis block."""
        flag = "YES" if self.needs_human else "no"
        themes = ", ".join(self.themes) if self.themes else "—"
        lines = [
            "  Analysis",
            "  --------",
            f"  Sentiment   : {self.sentiment.upper()}  ({self.stars}/5 stars)",
            f"  Themes      : {themes}",
            f"  Staff named : {self.mentions_staff_name or '—'}",
            f"  Needs human : {flag}",
        ]
        if self.needs_human:
            lines.append(f"  Reason      : {self.escalation_reason}")
        return "\n".join(lines)
