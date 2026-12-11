"""Analysis + drafting engines.

An ``Engine`` does two things:
  * ``analyze(review)``       -> a :class:`ReviewAnalysis`.
  * ``draft(review, analysis)`` -> a :class:`ReplyDraft`.

``MockEngine`` is pure stdlib (regex + keyword tables + templates),
deterministic, and needs no network or API key. ``ClaudeEngine`` uses
Anthropic's API when the SDK and a key are available, and otherwise falls back
to the mock. Both always run the deterministic classifier first so the
escalation flag can never be silently dropped.
"""
from __future__ import annotations

import os
from typing import Optional

from reviewreply import prompts
from reviewreply.classify import analyze_review
from reviewreply.reply import build_reply
from reviewreply.review import Review, ReviewAnalysis
from reviewreply.reply import ReplyDraft

# Model id used by ClaudeEngine when available.
CLAUDE_MODEL = "claude-sonnet-5-5"


class Engine:
    """Interface for analysis + drafting engines."""

    name = "engine"

    def analyze(self, review: Review) -> ReviewAnalysis:
        raise NotImplementedError

    def draft(self, review: Review, analysis: ReviewAnalysis) -> ReplyDraft:
        raise NotImplementedError


# ---------------------------------------------------------------------------
# MockEngine
# ---------------------------------------------------------------------------


class MockEngine(Engine):
    """Deterministic, stdlib-only engine. Good for demos, tests, and offline."""

    name = "MockEngine"

    def __init__(self, config: Optional[dict] = None) -> None:
        self.config = config or {}

    def analyze(self, review: Review) -> ReviewAnalysis:
        return analyze_review(review, self.config)

    def draft(self, review: Review, analysis: ReviewAnalysis) -> ReplyDraft:
        return build_reply(review, analysis, self.config)


# ---------------------------------------------------------------------------
# ClaudeEngine (guarded import)
# ---------------------------------------------------------------------------


class ClaudeEngine(Engine):
    """Uses Anthropic's API. Falls back to the mock if the SDK/key is missing.

    Safety-critical decisions (the ``needs_human`` escalation flag) are always
    taken from the deterministic classifier, never relaxed by the model.
    """

    name = "ClaudeEngine"

    def __init__(self, config: Optional[dict] = None) -> None:
        self.config = config or {}
        self._fallback = MockEngine(config)
        self._client = None
        try:
            import anthropic  # noqa: F401  (guarded, lazy)

            self._client = anthropic.Anthropic()
        except Exception as exc:  # pragma: no cover - needs real SDK/key
            print(f"[engine] Anthropic SDK unavailable ({exc}); using mock engine.")
            self._client = None

    def analyze(self, review: Review) -> ReviewAnalysis:
        # Deterministic analysis first so escalation is never missed.
        analysis = self._fallback.analyze(review)
        if self._client is None:
            return analysis
        try:  # pragma: no cover - requires live API
            import json as _json

            msg = self._client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=400,
                messages=[{
                    "role": "user",
                    "content": prompts.ANALYSIS_PROMPT.format(
                        stars=review.stars, text=review.text,
                    ),
                }],
            )
            data = _json.loads(msg.content[0].text)
            if data.get("sentiment") in ("positive", "neutral", "negative"):
                analysis.sentiment = data["sentiment"]
            if isinstance(data.get("themes"), list):
                analysis.themes = data["themes"] or analysis.themes
            if data.get("mentions_staff_name"):
                analysis.mentions_staff_name = data["mentions_staff_name"]
            # Escalation can only be ADDED by the model, never cleared.
            if data.get("needs_human"):
                analysis.needs_human = True
                analysis.escalation_reason = (
                    analysis.escalation_reason
                    or data.get("escalation_reason", "flagged by model")
                )
            if analysis.needs_human:
                analysis.sentiment = "negative"
        except Exception as exc:  # pragma: no cover
            print(f"[engine] Claude analysis failed ({exc}); kept deterministic result.")
        return analysis

    def draft(self, review: Review, analysis: ReviewAnalysis) -> ReplyDraft:
        # Never let the model draft a reply to an escalated review.
        if analysis.needs_human or self._client is None:
            return self._fallback.draft(review, analysis)
        try:  # pragma: no cover - requires live API
            system = prompts.SYSTEM_PROMPT.format(
                business_name=self.config.get("business_name", "us"),
                brand_voice=self.config.get("brand_voice", "warm"),
                do_not_say=", ".join(self.config.get("do_not_say", [])) or "none",
                signer=self.config.get("signer", ""),
            )
            msg = self._client.messages.create(
                model=CLAUDE_MODEL,
                max_tokens=300,
                system=system,
                messages=[{
                    "role": "user",
                    "content": prompts.DRAFT_PROMPT.format(
                        sentiment=analysis.sentiment,
                        stars=review.stars,
                        business_name=self.config.get("business_name", "us"),
                        brand_voice=self.config.get("brand_voice", "warm"),
                        signer=self.config.get("signer", ""),
                        contact=self.config.get("contact", "us"),
                        do_not_say=", ".join(self.config.get("do_not_say", [])) or "none",
                        text=review.text,
                    ),
                }],
            )
            text = msg.content[0].text.strip()
            base = self._fallback.draft(review, analysis)
            base.text = text
            return base
        except Exception as exc:  # pragma: no cover
            print(f"[engine] Claude drafting failed ({exc}); using mock draft.")
            return self._fallback.draft(review, analysis)


# ---------------------------------------------------------------------------
# Selection
# ---------------------------------------------------------------------------


def get_engine(config: Optional[dict] = None, prefer: Optional[str] = None) -> Engine:
    """Return the best available engine and print which one is active.

    Uses :class:`ClaudeEngine` only when ``ANTHROPIC_API_KEY`` is set AND the
    ``anthropic`` SDK imports. Otherwise returns :class:`MockEngine`.
    """
    config = config or {}
    if prefer == "mock":
        print("[engine] Using MockEngine (forced, stdlib-only, zero API calls).")
        return MockEngine(config)

    has_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    has_sdk = False
    try:
        import anthropic  # noqa: F401
        has_sdk = True
    except Exception:
        has_sdk = False

    if has_key and has_sdk:
        engine = ClaudeEngine(config)
        if engine._client is not None:
            print(f"[engine] Using ClaudeEngine (model {CLAUDE_MODEL}).")
            return engine
        print("[engine] Falling back to MockEngine.")
        return MockEngine(config)

    reason = []
    if not has_key:
        reason.append("no ANTHROPIC_API_KEY")
    if not has_sdk:
        reason.append("anthropic SDK not installed")
    print(f"[engine] Using MockEngine ({', '.join(reason)}).")
    return MockEngine(config)
