# ReviewReply architecture

ReviewReply is a small, readable Python package. The core is a **deterministic
pipeline** (`ReviewReplyAgent`) driven by a swappable **engine** that both
analyzes a review and drafts the reply.

```
reviewreply/
  cli.py        # demo / reply / chat entry points
  agent.py      # ReviewReplyAgent — ingest -> analyze -> draft
  engine.py     # MockEngine (stdlib) + ClaudeEngine (optional) + get_engine()
  review.py     # Review (input) + ReviewAnalysis (structured read)
  classify.py   # sentiment + themes + staff-name + escalation detection
  reply.py      # ReplyDraft + tone-matched template builders
  prompts.py    # simplified reference prompts (see IP note)
  config.py     # defaults + file + env config (voice, signer, do_not_say)
  store.py      # save drafts to replies/<id>.json and replies.jsonl
```

## The two layers

- **Agent (deterministic):** owns the pipeline — ingest a `Review`, run
  analysis, then draft a reply. It enforces the safety rule that an escalated
  review is never drafted as if it were ordinary.
- **Engine (swappable):** owns *understanding and wording*.
  - `MockEngine` — pure stdlib regex/keyword analysis + template drafting.
    Deterministic, offline, zero dependencies. Used for the demo, the tests,
    and offline operation.
  - `ClaudeEngine` — uses the Anthropic API when the SDK and `ANTHROPIC_API_KEY`
    are present; always runs the deterministic classifier first, so the
    escalation flag can only ever be *added* by the model, never cleared.

`get_engine()` picks the best available engine and prints which one is active.

## Flow of a review

```
            Review(text, stars, author, platform)
                         │
                         ▼
         engine.analyze(review)  →  ReviewAnalysis
           ├─ classify_sentiment(stars, text)   positive | neutral | negative
           ├─ detect_themes(text)               service, wait_time, value, ...
           ├─ detect_staff_name(text, staff)    "Mia" | None
           └─ detect_escalation(text)           needs_human + reason
                         │
                         ▼
         engine.draft(review, analysis)  →  ReplyDraft
           ├─ escalated?  → safe HOLDING reply + "human review required" note
           ├─ positive    → thank by name, reference a theme, invite back
           ├─ neutral     → thank, acknowledge mixed feedback, offer to improve
           └─ negative    → empathy, no fault admission, take it offline
                         │
                         ▼
             store.save_reply(...)  →  replies/<id>.json
                                        replies/replies.jsonl
```

## Escalation (the safety-critical bit)

`detect_escalation()` scans for four categories of serious signal:

- **injury or illness** (food poisoning, hospital, allergic reaction, burns)
- **health or safety hazard** (health code, mould, pests, contamination)
- **discrimination or harassment** (racism, slurs, harassment, assault)
- **legal action or threat** (lawyer, lawsuit, court, fraud, police)

Any hit sets `needs_human = True` with a short reason. For those reviews the
draft is a **short, safe holding reply** that moves the conversation offline and
admits nothing, plus a clear note that a manager or owner must handle it
personally. The model path can only add escalations, never remove them.

## Tone matching and safety in drafting

`reply.py` holds separate phrase banks for the three brand voices (friendly /
professional / warm). Negative replies are built to open with genuine empathy,
reference the specific problem, offer an offline contact, and never argue. A
final `_scrub()` pass guarantees a draft never contains a configured
`do_not_say` phrase (legal/liability admissions).

## What is not here

The production ReviewReply from DM WebSoft uses a proprietary prompt,
brand-voice, and reply-eval/safety layer that is not part of this public
reference. See `prompts.py` for the note, and the README for how to have it set
up for you and connected to your review platforms.
