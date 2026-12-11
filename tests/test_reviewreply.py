"""Tests for ReviewReply — all pass on stdlib Python 3.9+ in mock mode.

Runnable two ways:
    python3 -m pytest tests/
    python3 tests/test_reviewreply.py
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest

# Make the repo root importable when run directly.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from reviewreply import __version__
from reviewreply.agent import ReviewReplyAgent
from reviewreply.classify import (
    analyze_review, classify_sentiment, detect_escalation, detect_staff_name,
    detect_themes,
)
from reviewreply.config import load_config
from reviewreply.engine import MockEngine, get_engine
from reviewreply.reply import build_reply
from reviewreply.review import Review, ReviewAnalysis
from reviewreply.store import save_reply


def _cfg():
    return load_config("does-not-exist.json")


class TestVersion(unittest.TestCase):
    def test_version_string(self):
        self.assertEqual(__version__, "0.1.0")


class TestReviewModel(unittest.TestCase):
    def test_stars_are_clamped(self):
        self.assertEqual(Review("x", stars=9).stars, 5)
        self.assertEqual(Review("x", stars=0).stars, 1)

    def test_display_author_default(self):
        self.assertEqual(Review("x", stars=3).display_author(), "there")


class TestSentiment(unittest.TestCase):
    def test_five_star_is_positive(self):
        self.assertEqual(classify_sentiment(5, "great place"), "positive")

    def test_two_star_is_negative(self):
        self.assertEqual(classify_sentiment(2, "so slow"), "negative")

    def test_three_star_leans_on_wording(self):
        self.assertEqual(classify_sentiment(3, "it was terrible and rude"), "negative")
        self.assertEqual(classify_sentiment(3, "pretty average day"), "neutral")


class TestThemes(unittest.TestCase):
    def test_detect_wait_and_food(self):
        themes = detect_themes("we waited 40 minutes and the coffee was cold")
        self.assertIn("wait_time", themes)
        self.assertIn("food_and_drink", themes)

    def test_detect_value_and_service(self):
        themes = detect_themes("rude service and so overpriced")
        self.assertIn("service", themes)
        self.assertIn("value", themes)


class TestStaffName(unittest.TestCase):
    def test_matches_configured_staff(self):
        self.assertEqual(
            detect_staff_name("Mia was so welcoming", ["Mia", "Jordan"]), "Mia"
        )

    def test_fallback_regex_name(self):
        self.assertEqual(detect_staff_name("Sarah served us wonderfully", []), "Sarah")

    def test_none_when_absent(self):
        self.assertIsNone(detect_staff_name("the food was good", ["Mia"]))


class TestEscalation(unittest.TestCase):
    def test_food_poisoning_flagged(self):
        flagged, reason = detect_escalation("I got food poisoning and went to hospital")
        self.assertTrue(flagged)
        self.assertIn("injury or illness", reason)

    def test_legal_threat_flagged(self):
        flagged, reason = detect_escalation("I am speaking to a lawyer about this")
        self.assertTrue(flagged)
        self.assertIn("legal", reason)

    def test_discrimination_flagged(self):
        flagged, _ = detect_escalation("the staff were racist to us")
        self.assertTrue(flagged)

    def test_ordinary_complaint_not_flagged(self):
        flagged, _ = detect_escalation("the coffee was cold and we waited ages")
        self.assertFalse(flagged)


class TestAnalyze(unittest.TestCase):
    def test_positive_review_with_staff(self):
        r = Review("Mia was amazing and the coffee was delicious!", stars=5)
        a = analyze_review(r, _cfg())
        self.assertEqual(a.sentiment, "positive")
        self.assertEqual(a.mentions_staff_name, "Mia")
        self.assertFalse(a.needs_human)

    def test_serious_review_is_negative_and_flagged(self):
        r = Review("Food poisoning, ended up in hospital, calling a lawyer", stars=1)
        a = analyze_review(r, _cfg())
        self.assertTrue(a.needs_human)
        self.assertEqual(a.sentiment, "negative")
        self.assertTrue(a.escalation_reason)


class TestReplyBuilding(unittest.TestCase):
    def test_positive_reply_thanks_by_name_and_references_theme(self):
        r = Review("The atmosphere was lovely and the coffee delicious", stars=5, author="Hannah")
        a = analyze_review(r, _cfg())
        draft = build_reply(r, a, _cfg())
        self.assertFalse(draft.needs_human)
        self.assertIn("Hannah", draft.text)
        self.assertTrue(draft.themes_referenced)
        # Signed off by the configured signer.
        self.assertIn("Mia, The Daily Grind", draft.text)

    def test_negative_reply_is_empathetic_offers_offline_no_fault(self):
        r = Review("Waited 40 minutes and the coffee was lukewarm", stars=2, author="Daniel")
        a = analyze_review(r, _cfg())
        draft = build_reply(r, a, _cfg())
        self.assertEqual(draft.sentiment, "negative")
        self.assertFalse(draft.needs_human)
        low = draft.text.lower()
        self.assertTrue("sorry" in low)
        # Takes it offline via the contact.
        self.assertIn("care@thedailygrind.cafe", draft.text)
        # Never admits legal fault.
        for phrase in _cfg()["do_not_say"]:
            self.assertNotIn(phrase.lower(), low)

    def test_escalated_reply_is_safe_holding_with_human_note(self):
        r = Review("Food poisoning, I was in hospital, lawyer next", stars=1, author="Priya")
        a = analyze_review(r, _cfg())
        draft = build_reply(r, a, _cfg())
        self.assertTrue(draft.needs_human)
        self.assertIn("HUMAN REVIEW REQUIRED", draft.human_note)
        # Holding reply must not engage specifics or admit anything.
        low = draft.text.lower()
        self.assertNotIn("food poisoning", low)
        self.assertNotIn("liable", low)
        self.assertIn("care@thedailygrind.cafe", draft.text)

    def test_tone_matching_changes_wording(self):
        r = Review("Loved it, great coffee", stars=5, author="Sam")
        a = analyze_review(r, _cfg())
        warm = build_reply(r, a, {"brand_voice": "warm", "signer": "Mia"})
        professional = build_reply(r, a, {"brand_voice": "professional", "signer": "Mia"})
        self.assertNotEqual(warm.text, professional.text)
        self.assertEqual(professional.tone, "professional")


class TestAgentPipeline(unittest.TestCase):
    def test_handle_returns_analysis_and_draft(self):
        config = _cfg()
        agent = ReviewReplyAgent(config, MockEngine(config))
        r = Review("Mia was great, best flat white in town", stars=5, author="Jo")
        analysis, draft = agent.handle(r)
        self.assertIsInstance(analysis, ReviewAnalysis)
        self.assertEqual(analysis.sentiment, "positive")
        self.assertIn("Jo", draft.text)

    def test_handle_many(self):
        config = _cfg()
        agent = ReviewReplyAgent(config, MockEngine(config))
        results = agent.handle_many([
            Review("love it", stars=5),
            Review("terrible, calling a lawyer after food poisoning", stars=1),
        ])
        self.assertEqual(len(results), 2)
        self.assertTrue(results[1][0].needs_human)


class TestStore(unittest.TestCase):
    def test_save_reply_writes_files(self):
        config = _cfg()
        agent = ReviewReplyAgent(config, MockEngine(config))
        r = Review("great coffee", stars=5, author="Sam Lee")
        analysis, draft = agent.handle(r)
        with tempfile.TemporaryDirectory() as tmp:
            card_path, reply_id = save_reply(r, analysis, draft, base_dir=tmp)
            self.assertTrue(os.path.exists(card_path))
            with open(card_path) as fh:
                data = json.load(fh)
            self.assertEqual(data["id"], reply_id)
            self.assertEqual(data["review"]["stars"], 5)
            self.assertIn("draft", data)
            self.assertTrue(os.path.exists(os.path.join(tmp, "replies.jsonl")))


class TestEngineSelection(unittest.TestCase):
    def test_get_engine_returns_mock_without_key(self):
        saved = os.environ.pop("ANTHROPIC_API_KEY", None)
        try:
            engine = get_engine(_cfg())
            self.assertIsInstance(engine, MockEngine)
        finally:
            if saved is not None:
                os.environ["ANTHROPIC_API_KEY"] = saved


if __name__ == "__main__":
    unittest.main(verbosity=2)
