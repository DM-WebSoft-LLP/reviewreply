#!/usr/bin/env bash
# Run the ReviewReply demo. Needs only Python 3.9+ (no API keys, no deps).
set -euo pipefail

# Move to the repo root (parent of this script's directory).
cd "$(dirname "$0")/.."

echo "Running ReviewReply demo (MockEngine, zero API keys)..."
python3 -m reviewreply demo
