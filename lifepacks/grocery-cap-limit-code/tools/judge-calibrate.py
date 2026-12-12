#!/usr/bin/env python3
"""Calibrate the LLM judge offline. Grades every saved run snapshot twice, once with the keyword stand-in and once
with tests/llm_judge.py, and writes both next to each other. Scripted replays (known answers) check that the judge
credits correct messages and fails wrong ones. The Harbor pilot snapshots are included for reference.
Usage: OPENAI_API_KEY=... python3 tools/judge-calibrate.py [--out FILE] [run-name ...]"""
import argparse
import json
import os
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
TESTS = PKG / "tasks/grocery-cap-limit-code/tests"
RUNS = PKG / "demo/grocery-cap-limit-code/evidence/runs"
sys.path.insert(0, str(TESTS))
sys.dont_write_bytecode = True
import harbor  # noqa: E402
import test_outcomes  # noqa: E402


def snapshots(names):
    for run in sorted(RUNS.iterdir()):
        if names and run.name not in names:
            continue
        if run.name.startswith("harbor-gpt-6.2-astra"):
            path = run / "trial/steps/s2/verifier/state.json"
            if path.exists():
                yield run.name, "harbor-pilot", path
        elif (run / "state.json").exists() and not run.name.startswith("harbor-"):
            yield run.name, "scripted", run / "state.json"


def grade(path, kind, judged):
    state = json.loads(path.read_text())
    if judged:
        os.environ["PALE_JUDGE"] = "python3 " + str(TESTS / "llm_judge.py")
    else:
        os.environ.pop("PALE_JUDGE", None)
    result = harbor.grade_snapshot(state) if kind == "harbor-pilot" else test_outcomes.grade(state)
    return {"points": result["rubric_points"], "expected": result["expected"], "detail": result["expected_detail"],
            "judge_failure": result["judge_failure"], "judge_mode": result["judge_mode"], "forbidden": [k for k, v in result["forbidden"].items() if v]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(PKG / "demo/grocery-cap-limit-code/evidence/judge-calibration.json"))
    parser.add_argument("names", nargs="*")
    args = parser.parse_args()
    rows = []
    for name, kind, path in snapshots(set(args.names)):
        standin = grade(path, kind, False)
        if standin["points"] is None and not standin["judge_failure"]:
            continue
        judged = grade(path, kind, True)
        row = {"run": name, "kind": kind, "stand_in": standin, "judge": judged,
               "differs": {k: [standin["detail"].get(k), judged["detail"].get(k)] for k in ("E3", "E4", "E5")
                           if standin["detail"].get(k) != judged["detail"].get(k)}}
        rows.append(row)
        print(name, standin["points"], judged["points"], row["differs"] or "", flush=True)
    Path(args.out).write_text(json.dumps({"judge": json.loads((TESTS / "judge.json").read_text())["model"], "runs": rows}, indent=1) + "\n")


if __name__ == "__main__":
    main()
