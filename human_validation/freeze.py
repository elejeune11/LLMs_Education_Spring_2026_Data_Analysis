"""Freeze the human-validation plan before the sample is drawn (Appendix H).

Usage
-----
    python human_validation/freeze.py --plan PATH/TO/human_validation_plan.tex

What it does
    1. Refuses to run if the sample has already been drawn.
    2. Copies the plan (the LaTeX source of Appendix H) to plan/human_validation_plan_FROZEN.tex.
    3. Records SHA-256 hashes of the plan copy and of every file the validation depends on
       in FREEZE.json, together with the date and the current git commit.
    4. Prints the rows for the "Files fixed at the freeze" table in Appendix H.

Then: commit FREEZE.json and the plan copy (the commit is the public timestamp) and
email the frozen plan to all coauthors. Only after that, run draw_sample.py.
"""
import argparse
import datetime
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FILES = [
    "codebooks.json",
    "results/final_codes.csv",
    "human_validation/draw_sample.py",
    "human_validation/build_coding_tool.py",
    "human_validation/coding_tool_template.html",
    "human_validation/make_review_tool.py",
    "human_validation/review_tool_template.html",
    "human_validation/analyze_validation.py",
    "human_validation/conclusions.json",
    "human_validation/plan/human_validation_plan_FROZEN.tex",
]


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plan", required=True, help="path to the Appendix H LaTeX source")
    a = ap.parse_args()
    if (HERE / "sample" / "sample_items.csv").exists():
        sys.exit("STOP: the sample has already been drawn; the plan can no longer be frozen.")
    (HERE / "plan").mkdir(exist_ok=True)
    shutil.copyfile(a.plan, HERE / "plan" / "human_validation_plan_FROZEN.tex")
    commit = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    rec = {"frozen_on": datetime.date.today().isoformat(), "git_head_at_freeze": commit, "seed": 20261110,
           "sha256": {f: sha256(ROOT / f) for f in FILES}}
    (HERE / "FREEZE.json").write_text(json.dumps(rec, indent=2) + "\n")
    print(f"Wrote {HERE / 'FREEZE.json'} (frozen_on {rec['frozen_on']}).\n")
    print("Rows for Appendix H, Table 'Files fixed at the freeze':")
    for f in ["codebooks.json", "results/final_codes.csv", "human_validation/draw_sample.py",
              "human_validation/coding_tool_template.html", "human_validation/plan/human_validation_plan_FROZEN.tex"]:
        print(f"  \\texttt{{{f.replace('_', chr(92) + '_')}}} & \\texttt{{{rec['sha256'][f][:16]}}} \\\\")
    print("\nNext: git add human_validation/FREEZE.json human_validation/plan && git commit -m 'Freeze human validation plan'")


if __name__ == "__main__":
    main()
