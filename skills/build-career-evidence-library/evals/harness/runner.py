from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from .adapters import ManualAdapter, OpenAIAdapter
from .config import RESULTS_ROOT, SCENARIO_ROOT
from .deterministic_scorer import score
from .interviewer import conduct_interview
from .report import write_report
from .semantic_scorer import semantic_score
from .simulator import UserSimulator


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def run_scenario(name, mode, runs, adapter_name, results_root=RESULTS_ROOT):
    directory = SCENARIO_ROOT / name
    public_profile = load_json(directory / "public-profile.json")
    hidden_truth = load_json(directory / "hidden-truth.json")
    response_bank = load_json(directory / "response-bank.json")
    skill_path = SCENARIO_ROOT.parent.parent / "SKILL.md"
    if not skill_path.is_file():
        skill_path = Path(sys.prefix) / "share" / "build-career-evidence-library" / "SKILL.md"
    skill_text = skill_path.read_text(encoding="utf-8") if mode == "skill" else ""
    results = []
    for run in range(1, runs + 1):
        adapter = ManualAdapter() if adapter_name == "manual" else OpenAIAdapter()
        transcript, question_count = conduct_interview(
            adapter, UserSimulator(response_bank), public_profile, mode, skill_text
        )
        metrics = score(transcript, hidden_truth, mode)
        payload = {
            "scenario": name,
            "mode": mode,
            "run": run,
            "adapter": adapter_name,
            "question_count": question_count,
            "metrics": metrics,
            "semantic_score": semantic_score(metrics),
            "transcript": transcript,
        }
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        write_report(results_root / adapter_name / name / mode / f"{stamp}-run-{run}.json", payload)
        results.append(payload)
    return results


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--scenario", required=True)
    parser.add_argument("--mode", choices=("skill", "baseline"), required=True)
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--adapter", choices=("manual", "openai"), default="manual")
    args = parser.parse_args(argv)
    results = run_scenario(args.scenario, args.mode, args.runs, args.adapter)
    print(
        json.dumps(
            {
                "runs": len(results),
                "hard_failures": sum(len(r["metrics"]["hard_failures"]) for r in results),
                "mean_score": sum(r["semantic_score"] for r in results) / len(results),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
