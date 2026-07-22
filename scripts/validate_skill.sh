#!/usr/bin/env bash
set -euo pipefail
skill_creator_root="${SKILL_CREATOR_ROOT:-/Users/zanderkong/.codex/skills/.system/skill-creator}"
if [[ -f "$skill_creator_root/scripts/quick_validate.py" ]]; then
  if python -c 'import yaml' >/dev/null 2>&1; then
    python "$skill_creator_root/scripts/quick_validate.py" skills/build-career-evidence-library
  elif [[ -x /usr/bin/python3 ]] && /usr/bin/python3 -c 'import yaml' >/dev/null 2>&1; then
    /usr/bin/python3 "$skill_creator_root/scripts/quick_validate.py" skills/build-career-evidence-library
  else
    python scripts/quick_validate.py skills/build-career-evidence-library
  fi
else
  python scripts/quick_validate.py skills/build-career-evidence-library
fi
