#!/usr/bin/env bash
set -euo pipefail
project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export PYTHONPATH="$project_root/skills/build-career-evidence-library${PYTHONPATH:+:$PYTHONPATH}"
python -m evals.harness.runner --scenario technical-rd --mode skill --runs 1 --adapter manual
python -m evals.harness.downstream_runner --all
