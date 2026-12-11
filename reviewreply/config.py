"""Configuration loading for ReviewReply.

Defaults -> optional ``reviewreply.config.json`` -> environment overrides.
Pure stdlib so it loads with no third-party packages.
"""
from __future__ import annotations

import json
import os
from typing import Any, Dict

DEFAULTS: Dict[str, Any] = {
    "business_name": "The Daily Grind",
    # One of: friendly | professional | warm
    "brand_voice": "warm",
    # How replies sign off.
    "signer": "Mia, The Daily Grind",
    # Where to invite an unhappy customer to continue the conversation offline.
    "contact": "care@thedailygrind.cafe",
    # Team names help recognise when a reviewer thanks someone by name.
    "staff": ["Mia", "Jordan", "Sofia", "Leo"],
    # Phrases a public reply must never contain (legal/liability admissions).
    "do_not_say": [
        "our fault",
        "we are liable",
        "we were negligent",
        "negligent",
        "we admit",
        "compensation",
        "we will pay",
        "lawsuit",
        "sue",
    ],
}

# Map config keys to environment variable names for simple overrides.
_ENV_OVERRIDES = {
    "business_name": "REVIEWREPLY_BUSINESS_NAME",
    "brand_voice": "REVIEWREPLY_BRAND_VOICE",
    "signer": "REVIEWREPLY_SIGNER",
    "contact": "REVIEWREPLY_CONTACT",
}

DEFAULT_CONFIG_PATH = "reviewreply.config.json"


def load_config(path: str = DEFAULT_CONFIG_PATH) -> Dict[str, Any]:
    """Load configuration, layering file and environment over the defaults."""
    config: Dict[str, Any] = dict(DEFAULTS)

    if path and os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                file_config = json.load(fh)
            if isinstance(file_config, dict):
                config.update(file_config)
        except (OSError, ValueError) as exc:  # pragma: no cover - defensive
            print(f"[config] Could not read {path}: {exc}. Using defaults.")

    for key, env_name in _ENV_OVERRIDES.items():
        env_value = os.environ.get(env_name)
        if env_value:
            config[key] = env_value

    return config
