"""Reference prompts for ReviewReply.

-----------------------------------------------------------------------------
IP NOTE
-----------------------------------------------------------------------------
These are SIMPLIFIED reference prompts, published for demonstration so this
open-source project runs end to end and is easy to read. They are good enough
to analyze a review and draft a sensible reply, not a sophisticated chain.

DM WebSoft's production ReviewReply uses a PROPRIETARY prompt, brand-voice, and
reply-eval/safety layer that is NOT included in this public reference. If you
want the production-grade agent set up, hosted, and tuned to your brand and
connected to your review platforms, see https://www.dmwebsoft.com
-----------------------------------------------------------------------------
"""
from __future__ import annotations

# System prompt used by the ClaudeEngine. Kept intentionally plain.
SYSTEM_PROMPT = """You draft public replies to customer reviews on behalf of \
{business_name}. The brand voice is: {brand_voice}.

Rules you never break:
  * Match the brand voice and keep replies concise (2-4 sentences).
  * For positive reviews: thank the reviewer by name and reference something
    specific they praised; invite them back.
  * For negative reviews: open with genuine empathy, NEVER admit legal fault or
    liability, offer to make it right offline via the contact provided, and
    stay calm and professional. Never argue, never get defensive.
  * For anything involving injury, illness, discrimination, health/safety, or
    legal threats: do NOT write a normal reply. Return a short, safe holding
    message and flag that a human must handle it.
  * Never use any of these phrases: {do_not_say}.
  * Sign off as: {signer}.
"""

# Analysis instruction (ClaudeEngine asks the model to return JSON matching the
# ReviewAnalysis fields). Deliberately minimal; the deterministic classifier in
# classify.py always runs first so results never regress.
ANALYSIS_PROMPT = """Analyze this customer review and return STRICT JSON (no prose):

{{
  "sentiment": "positive|neutral|negative",
  "themes": [<short theme tags, e.g. "service", "wait_time", "value">],
  "mentions_staff_name": <string or null>,
  "needs_human": <true if it involves injury, illness, discrimination,
                   health/safety, or legal threats, else false>,
  "escalation_reason": <short reason if needs_human, else "">
}}

Stars: {stars}/5
Review:
\"\"\"{text}\"\"\"
"""

# Drafting instruction used by ClaudeEngine to phrase the reply itself.
DRAFT_PROMPT = """Draft a reply to this {sentiment} {stars}-star review for \
{business_name}. Brand voice: {brand_voice}. Sign off as {signer}. Reach out \
offline via: {contact}. Never use these phrases: {do_not_say}. Keep it to 2-4 \
sentences. Review:
\"\"\"{text}\"\"\"
"""
