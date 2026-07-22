from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parents[1]
SCENARIO_ROOT = EVAL_ROOT / "scenarios"
RESULTS_ROOT = EVAL_ROOT / "results"
DEFAULT_MODEL = "gpt-5-mini"
MAX_QUESTIONS = 3
