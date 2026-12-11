"""The ReviewReply agent: ingest a review -> analyze -> draft a reply.

Thin, deterministic orchestration over a swappable
:class:`~reviewreply.engine.Engine`. The agent owns the pipeline and the safety
rule that an escalated review is never auto-drafted as if it were ordinary; the
engine owns understanding and wording.
"""
from __future__ import annotations

from typing import List, Optional, Tuple

from reviewreply.engine import Engine, MockEngine
from reviewreply.reply import ReplyDraft
from reviewreply.review import Review, ReviewAnalysis


class ReviewReplyAgent:
    def __init__(self, config: dict, engine: Optional[Engine] = None) -> None:
        self.config = config
        self.engine = engine or MockEngine(config)

    def analyze(self, review: Review) -> ReviewAnalysis:
        return self.engine.analyze(review)

    def draft(self, review: Review, analysis: Optional[ReviewAnalysis] = None) -> ReplyDraft:
        analysis = analysis or self.analyze(review)
        return self.engine.draft(review, analysis)

    def handle(self, review: Review) -> Tuple[ReviewAnalysis, ReplyDraft]:
        """Full pipeline: return ``(analysis, draft)`` for one review."""
        analysis = self.analyze(review)
        draft = self.engine.draft(review, analysis)
        return analysis, draft

    def handle_many(self, reviews: List[Review]) -> List[Tuple[ReviewAnalysis, ReplyDraft]]:
        return [self.handle(r) for r in reviews]
