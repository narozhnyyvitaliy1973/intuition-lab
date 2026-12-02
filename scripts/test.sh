#!/usr/bin/env sh
# Run the automated test suite (CI / Linux). Assumes the package is installed in the active env.
set -eu
cd "$(dirname "$0")/.."
python -m pytest "$@"
