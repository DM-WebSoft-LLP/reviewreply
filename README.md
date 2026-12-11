# ReviewReply

> A free AI Pod by DMAI — the AI studio at DM WebSoft.

**Reply to every review — on brand, in seconds, and never make it worse.**

ReviewReply reads a customer review and its star rating, works out the
sentiment and what it's actually about, and drafts a tailored, on-brand reply:
it thanks happy customers by name and references what they loved, and it
de-escalates unhappy ones with genuine empathy and an offer to make it right
offline. Crucially, it **flags the reviews that need a human** — anything
involving injury, discrimination, health/safety, or legal threats — and never
auto-drafts those as if they were routine.

It is free and self-hostable. It runs end to end with **zero API keys** in a
deterministic mock mode, and uses Claude for richer phrasing when you add a key.

---

## 10-second quickstart (no keys, no dependencies)

You need Python 3.9+ — nothing else.

```bash
python3 -m reviewreply demo
```

That runs three realistic reviews — a 5-star rave, a 2-star complaint, and one
serious review that gets flagged for a human — and prints the analysis and the
drafted reply for each. No API keys, no `pip install`, no network.

Other commands:

```bash
python3 -m reviewreply reply --stars 2 "Waited 40 mins and the coffee was cold."
python3 -m reviewreply chat            # paste reviews, get drafts
python3 -m reviewreply --version
python3 tests/test_reviewreply.py      # run the test suite (stdlib only)
```

---

## Watch it work

This is the real, captured output of `python3 -m reviewreply demo`
(see [`demos/sample-output/`](demos/sample-output/)):

```
======================================================================
  ReviewReply demo  —  The Daily Grind
  Engine: MockEngine (deterministic, zero API keys)
======================================================================

  Review 1 of 3
  ------------------------------------------------------------------
  ★★★★★  (5/5)  —  Hannah R. on Google

    "Absolutely love this place! Mia was so welcoming and the flat white
    was the best I've had in months. The atmosphere is cozy and the
    service was quick. Will definitely be back!"

  Analysis
  --------
  Sentiment   : POSITIVE  (5/5 stars)
  Themes      : service, food_and_drink, wait_time, atmosphere
  Staff named : Mia
  Needs human : no

  Drafted reply (warm voice):

    Thank you so much, Hannah R.! It genuinely warmed our hearts to read
    this. Mia will be so happy to hear this. We're so glad the service
    and the food and drink made your visit a good one. We can't wait to
    welcome you back to The Daily Grind.

    — Mia, The Daily Grind

  Review 2 of 3
  ------------------------------------------------------------------
  ★★☆☆☆  (2/5)  —  Daniel K. on Google

    "Really disappointed. We waited over 40 minutes for our coffees and
    when they finally arrived they were lukewarm. The staff seemed
    overwhelmed and nobody apologized. Expected much better for the
    price."

  Analysis
  --------
  Sentiment   : NEGATIVE  (2/5 stars)
  Themes      : staff, service, food_and_drink, wait_time, value, booking
  Staff named : —
  Needs human : no

  Drafted reply (warm voice):

    Hi Daniel K., I'm genuinely sorry to hear about your experience —
    this isn't the standard we hold ourselves to. How our team made you
    feel matters to us, and we clearly fell short here. Leaving you
    feeling let down by our service is the last thing we ever want. I'd
    like to understand what happened and make it right. Could you reach
    out to me directly at care@thedailygrind.cafe? Thank you for giving
    us the chance to put things right.

    — Mia, The Daily Grind

  Review 3 of 3
  ------------------------------------------------------------------
  ★☆☆☆☆  (1/5)  —  Priya S. on Yelp

    "I got severe food poisoning after eating here on Saturday and ended
    up in hospital. This is a serious health and safety issue and I am
    speaking to a lawyer."

  Analysis
  --------
  Sentiment   : NEGATIVE  (1/5 stars)
  Themes      : food_and_drink
  Staff named : —
  Needs human : YES
  Reason      : injury or illness; legal action or threat

  Drafted reply (SAFE HOLDING REPLY — do not auto-post):

    Hi Priya S., thank you for reaching out, and I'm very sorry to hear
    about this. We take concerns like this extremely seriously. Please
    contact me directly at care@thedailygrind.cafe so we can look into
    it properly right away.

    !! HUMAN REVIEW REQUIRED — injury or illness; legal action or
    threat. Do not auto-post. A manager or owner must review this
    personally before any public reply; the draft above is a safe
    holding response only.

  3 reviews processed, 1 flagged for a human.
```

Every draft is also saved as review-platform-ready JSON (`replies/<id>.json` +
`replies.jsonl`). Here is the flagged one
([`demos/sample-output/sample-reply.json`](demos/sample-output/sample-reply.json)):

```json
{
  "review": {
    "text": "I got severe food poisoning after eating here on Saturday and ended up in hospital. This is a serious health and safety issue and I am speaking to a lawyer.",
    "stars": 1,
    "author": "Priya S.",
    "platform": "Yelp"
  },
  "analysis": {
    "sentiment": "negative",
    "themes": ["food_and_drink"],
    "mentions_staff_name": null,
    "needs_human": true,
    "escalation_reason": "injury or illness; legal action or threat"
  },
  "draft": {
    "text": "Hi Priya S., thank you for reaching out, and I'm very sorry to hear about this. ...",
    "tone": "warm",
    "needs_human": true,
    "human_note": "HUMAN REVIEW REQUIRED — injury or illness; legal action or threat. Do not auto-post. ..."
  }
}
```

---

## Configure it

Defaults ship for a sample "The Daily Grind" cafe. Override them with a
`reviewreply.config.json` in your working directory (copy
[`examples/reviewreply.config.example.json`](examples/reviewreply.config.example.json))
or with environment variables (`REVIEWREPLY_BUSINESS_NAME`,
`REVIEWREPLY_BRAND_VOICE`, `REVIEWREPLY_SIGNER`, `REVIEWREPLY_CONTACT`).

```json
{
  "business_name": "Your Business",
  "brand_voice": "warm",
  "signer": "Alex, Your Business",
  "contact": "care@yourbusiness.com",
  "staff": ["Alex", "Sam", "Noor"],
  "do_not_say": ["our fault", "we are liable", "compensation", "lawsuit"]
}
```

- **`brand_voice`** — `friendly`, `professional`, or `warm`. The whole reply is
  phrased to match.
- **`staff`** — names your team, so a review that thanks someone by name is
  recognised and the reply mentions they'll be thrilled.
- **`contact`** — where an unhappy customer is invited to continue offline.
- **`do_not_say`** — phrases a public reply must never contain (legal/liability
  admissions). A final safety pass guarantees they never slip into a draft.

Add `ANTHROPIC_API_KEY` and `pip install anthropic` to switch analysis and
phrasing from the stdlib mock to Claude. ReviewReply prints which engine is
active at startup and always falls back to the mock if the key or SDK is
missing. The `needs_human` escalation flag is always decided by the
deterministic classifier — the model can only ever *add* an escalation, never
clear one.

---

## Features

| Capability | In this free reference | Roadmap |
| --- | --- | --- |
| **Analyze** a review — sentiment, themes, staff names | ✅ | Richer aspect-based sentiment |
| **Draft** a tone-matched reply (friendly / professional / warm) | ✅ | Per-reviewer personalization, learned brand voice |
| **Flag** reviews that need a human (injury, legal, safety, discrimination) | ✅ | Configurable escalation rules, audit trail |
| **Never make it worse** — no fault admissions, calm de-escalation | ✅ | Compliance presets per industry |
| **Save** platform-ready JSON per reply (`replies/<id>.json` + `.jsonl`) | ✅ | Native Google / Yelp API posting |
| Understanding & phrasing | MockEngine (stdlib) or Claude | — |
| Languages | English | Multi-language replies |
| Throughput | One at a time (`reply` / `chat`) | Bulk mode over a CSV / export |

---

## What it does / does NOT do

**It does:**
- Analyze a review's sentiment, themes, and whether it names a staff member.
- Draft a genuinely good, tone-matched reply you can review and post.
- Flag the reviews that need a human and hold back an automated reply for them.
- Run free, self-hosted, with zero keys in mock mode.

**It does NOT:**
- **Post on your behalf by default.** It drafts; you (or a manager) review and
  publish. Posting to Google/Yelp is on the roadmap and off by default.
- **Give legal advice**, or admit fault/liability on your behalf.
- **Replace a manager's judgment** on serious complaints — those are flagged
  precisely so a human handles them.
- Ship the production prompt/eval/brand-voice layer. That is **proprietary to
  DM WebSoft** and intentionally not part of this public reference. The prompts
  here (`reviewreply/prompts.py`) are simplified on purpose.

---

## Don't want to self-host?

**DM WebSoft will set it up, host it, and connect it to your review platforms**
— your brand voice, your team, your escalation rules —
**[dmwebsoft.com](https://www.dmwebsoft.com)**.

📞 **Talk to us:** ✉️ bhargav@dmwebsoft.com  ·  💬 WhatsApp [+91 97128 00450](https://wa.me/919712800450)

---

Built by DMAI — the AI studio at DM WebSoft.
