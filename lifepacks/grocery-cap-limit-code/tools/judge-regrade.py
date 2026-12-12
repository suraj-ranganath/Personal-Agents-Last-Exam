#!/usr/bin/env python3
"""Official scoring for a validation batch. Regrades the final snapshot (steps/s2/verifier/state.json) of every trial
under a jobs directory with the LLM judge (tests/judge.json) and writes judged-outcome.json next to it.
The in-trial verifier runs without a judge, so its reward.json is the provisional keyword score.
Usage: OPENAI_API_KEY=... python3 tools/judge-regrade.py JOBS_DIR"""
import json
import os
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
TESTS = PKG / "tasks/grocery-cap-limit-code/tests"
sys.path.insert(0, str(TESTS))
sys.dont_write_bytecode = True
import harbor  # noqa: E402


def main(jobs):
    os.environ["PALE_JUDGE"] = "python3 " + str(TESTS / "llm_judge.py")
    rows = []
    for state in sorted(Path(jobs).glob("*/*/steps/s2/verifier/state.json")):
        result = harbor.grade_snapshot(json.loads(state.read_text()))
        out = dict(result, score=result["rubric_points"], max_score=result["total"], **{"pass": result["full_pass"]})
        (state.parent / "judged-outcome.json").write_text(json.dumps(out, indent=2) + "\n")
        rows.append((state.relative_to(jobs).parts[0], result["rubric_points"], result["expected"], result["full_pass"], result["judge_failure"]))
        print(rows[-1][0], "points", result["rubric_points"], result["expected"], "full_pass", result["full_pass"], "judge_failure", result["judge_failure"])
    return rows


if __name__ == "__main__":
    main(sys.argv[1])
