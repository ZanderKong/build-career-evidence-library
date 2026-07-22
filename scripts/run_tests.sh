#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$project_root/skills/build-career-evidence-library${PYTHONPATH:+:$PYTHONPATH}"
python -m unittest discover -s skills/build-career-evidence-library/evals -p 'test_*.py' -v
