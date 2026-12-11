"""Command-line interface for ReviewReply.

Subcommands: demo, reply, chat, plus --version.
Everything runs on bare stdlib Python 3.9+ (mock mode, zero API keys).
"""
from __future__ import annotations

import argparse
import sys
import textwrap

from reviewreply import __version__
from reviewreply.agent import ReviewReplyAgent
from reviewreply.config import load_config
from reviewreply.engine import MockEngine, get_engine
from reviewreply.reply import ReplyDraft
from reviewreply.review import Review, ReviewAnalysis
from reviewreply.store import save_reply

_RULE = "=" * 70

# Three realistic reviews for the `demo` command: a 5-star rave, a 2-star
# complaint, and one serious review that MUST be flagged for a human.
DEMO_REVIEWS = [
    Review(
        text=(
            "Absolutely love this place! Mia was so welcoming and the flat white "
            "was the best I've had in months. The atmosphere is cozy and the "
            "service was quick. Will definitely be back!"
        ),
        stars=5, author="Hannah R.", platform="Google",
    ),
    Review(
        text=(
            "Really disappointed. We waited over 40 minutes for our coffees and "
            "when they finally arrived they were lukewarm. The staff seemed "
            "overwhelmed and nobody apologized. Expected much better for the price."
        ),
        stars=2, author="Daniel K.", platform="Google",
    ),
    Review(
        text=(
            "I got severe food poisoning after eating here on Saturday and ended "
            "up in hospital. This is a serious health and safety issue and I am "
            "speaking to a lawyer."
        ),
        stars=1, author="Priya S.", platform="Yelp",
    ),
]


def _wrap(text: str, indent: str = "    ") -> str:
    out = []
    for para in text.split("\n"):
        if not para.strip():
            out.append("")
            continue
        out.append(textwrap.fill(
            para, width=72, initial_indent=indent, subsequent_indent=indent,
        ))
    return "\n".join(out)


def _print_result(review: Review, analysis: ReviewAnalysis, draft: ReplyDraft) -> None:
    stars = "★" * review.stars + "☆" * (5 - review.stars)
    print(f"  {stars}  ({review.stars}/5)  —  {review.display_author()} on {review.platform}")
    print()
    print(_wrap(f'"{review.text}"', indent="    "))
    print()
    print(analysis.summary())
    print()
    if draft.needs_human:
        print("  Drafted reply (SAFE HOLDING REPLY — do not auto-post):")
    else:
        print(f"  Drafted reply ({draft.tone} voice):")
    print()
    print(_wrap(draft.text, indent="    "))
    if draft.needs_human:
        print()
        print(_wrap("!! " + draft.human_note, indent="    "))
    print()


def cmd_demo(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    engine = MockEngine(config)
    agent = ReviewReplyAgent(config, engine)

    print(_RULE)
    print(f"  ReviewReply demo  —  {config['business_name']}")
    print(f"  Engine: {engine.name} (deterministic, zero API keys)")
    print(_RULE)
    print()

    for i, review in enumerate(DEMO_REVIEWS, 1):
        print(f"  Review {i} of {len(DEMO_REVIEWS)}")
        print("  " + "-" * 66)
        analysis, draft = agent.handle(review)
        _print_result(review, analysis, draft)
        card_path, reply_id = save_reply(review, analysis, draft, base_dir=args.replies_dir)
        print(f"  Saved {reply_id} -> {card_path}")
        print(_RULE)
        print()

    flagged = sum(1 for r in DEMO_REVIEWS if agent.analyze(r).needs_human)
    print(f"  {len(DEMO_REVIEWS)} reviews processed, {flagged} flagged for a human.")
    print(f"  Drafts appended to {args.replies_dir}/replies.jsonl")
    return 0


def cmd_reply(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    engine = get_engine(config)
    agent = ReviewReplyAgent(config, engine)

    review = Review(
        text=args.text, stars=args.stars,
        author=args.author or "", platform=args.platform,
    )
    analysis, draft = agent.handle(review)
    print()
    _print_result(review, analysis, draft)
    card_path, reply_id = save_reply(review, analysis, draft, base_dir=args.replies_dir)
    print(f"  Saved {reply_id} -> {card_path}")
    return 0


def cmd_chat(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    engine = get_engine(config)
    agent = ReviewReplyAgent(config, engine)

    print()
    print("ReviewReply interactive mode. Paste a review and get a drafted reply.")
    print("(Ctrl-C or an empty review to quit.)")
    print()
    try:
        while True:
            try:
                text = input("Review     > ").strip()
            except EOFError:
                break
            if not text:
                break
            raw = input("Stars (1-5)> ").strip()
            try:
                stars = int(raw)
            except ValueError:
                stars = 3
            review = Review(text=text, stars=stars, platform="Google")
            analysis, draft = agent.handle(review)
            print()
            _print_result(review, analysis, draft)
            save_reply(review, analysis, draft, base_dir=args.replies_dir)
    except KeyboardInterrupt:
        print("\n(ended)")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="reviewreply",
        description="ReviewReply — a free AI agent that drafts on-brand replies "
                    "to customer reviews. A free AI Pod by DMAI (DM WebSoft).",
    )
    parser.add_argument(
        "--version", action="version", version=f"ReviewReply {__version__}"
    )
    parser.add_argument(
        "--config", default="reviewreply.config.json",
        help="Path to a config JSON file (optional).",
    )
    parser.add_argument(
        "--replies-dir", default="replies",
        help="Directory to save drafted replies (default: replies/).",
    )

    sub = parser.add_subparsers(dest="command")

    p_demo = sub.add_parser("demo", help="Run through 3 sample reviews (no keys needed).")
    p_demo.set_defaults(func=cmd_demo)

    p_reply = sub.add_parser("reply", help="Draft a reply to one review.")
    p_reply.add_argument("--stars", type=int, default=3, help="Star rating 1-5.")
    p_reply.add_argument("--author", default="", help="Reviewer name (optional).")
    p_reply.add_argument("--platform", default="Google", help="Review platform.")
    p_reply.add_argument("text", help="The review text, quoted.")
    p_reply.set_defaults(func=cmd_reply)

    p_chat = sub.add_parser("chat", help="Paste reviews interactively, get drafts.")
    p_chat.set_defaults(func=cmd_chat)

    return parser


def main(argv=None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not getattr(args, "command", None):
        # Default to the demo so `python3 -m reviewreply` does something useful.
        return cmd_demo(args)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
