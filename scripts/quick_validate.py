#!/usr/bin/env python3
"""Portable CI checks complementing the official skill-creator validator."""

import re
import sys
from pathlib import Path


def fail(message):
    print(f"ERROR: {message}", file=sys.stderr)
    return 1


def main(argv=None):
    argv = argv or sys.argv[1:]
    if len(argv) != 1:
        return fail("usage: quick_validate.py <skill-directory>")
    root = Path(argv[0])
    skill = root / "SKILL.md"
    if not skill.is_file():
        return fail("SKILL.md is missing")
    text = skill.read_text(encoding="utf-8")
    match = re.match(r"\A---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        return fail("SKILL.md needs YAML frontmatter")
    keys = re.findall(r"^([a-z_]+):", match.group(1), re.MULTILINE)
    if keys != ["name", "description"]:
        return fail("frontmatter must contain only name then description")
    name = re.search(r"^name:\s*(.+)$", match.group(1), re.MULTILINE).group(1).strip()
    if name != root.name:
        return fail("frontmatter name must equal directory name")
    if (root / "README.md").exists():
        return fail("README.md must remain at repository root, not inside the Skill")
    agent = (root / "agents" / "openai.yaml").read_text(encoding="utf-8")
    top_level = re.findall(r"^([a-z_]+):", agent, re.MULTILINE)
    agent_keys = re.findall(r"^  ([a-z_]+):", agent, re.MULTILINE)
    if top_level != ["interface"] or agent_keys != ["display_name", "short_description", "default_prompt"]:
        return fail("agents/openai.yaml has unexpected keys")
    required = [
        "careerlib/cli.py",
        "scripts/career_library.py",
        "references/mutation-protocol.md",
        "references/migration-guide.md",
        "references/schemas/common.schema.json",
        "evals/harness/runner.py",
    ]
    missing = [value for value in required if not (root / value).is_file()]
    if missing:
        return fail("missing required files: " + ", ".join(missing))
    print("Skill validation passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
