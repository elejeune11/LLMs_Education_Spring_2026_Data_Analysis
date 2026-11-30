"""Build the disagreement-review page (Appendix H, Procedure step 2).

Run this only AFTER the blind coding export has been committed to git. The
script checks this and refuses to run otherwise, so the order "code blind ->
commit -> unblind" is enforced and visible in the git history.

Usage
-----
    python human_validation/make_review_tool.py coding/human_codes_<...>.csv

Inputs
    coding/human_codes_*.csv              blind export from coding_tool.html
    sample/KEY_DO_NOT_OPEN/sample_key.csv machine codes (opened here for the first time)
Output
    review/review_tool.html               one card per response where the code sets differ

The review page shows both code sets labeled (the review is not blind, as
Appendix H states). For each response the coder records which set fits the
codebook better (human / llm / both / neither) and the main reason they differ
(ambiguous response / codebook gap / misapplication). Export the decisions CSV
into review/ and commit it.
"""
import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
KEY = HERE / "sample" / "KEY_DO_NOT_OPEN" / "sample_key.csv"


def codeset(s):
    return sorted({c.strip() for c in (s or "").replace(",", ";").replace("|", ";").split(";") if c.strip()})


def committed(path):
    """True if path is tracked by git and has no uncommitted changes."""
    try:
        rel = Path(path).resolve().relative_to(ROOT)
    except ValueError:
        return False
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(rel)],
                             capture_output=True).returncode == 0
    clean = subprocess.run(["git", "-C", str(ROOT), "diff", "--quiet", "HEAD", "--", str(rel)],
                           capture_output=True).returncode == 0
    return tracked and clean


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("human_csv")
    ap.add_argument("--key", default=str(KEY))
    ap.add_argument("--items", default=str(HERE / "sample" / "sample_items.csv"))
    ap.add_argument("--out", default=str(HERE / "review" / "review_tool.html"))
    ap.add_argument("--skip-git-check", action="store_true", help="testing only")
    a = ap.parse_args()

    if not a.skip_git_check and not committed(a.human_csv):
        sys.exit(f"STOP: {a.human_csv} is not committed to git (or has uncommitted changes).\n"
                 "Commit the blind export first:  git add <file> && git commit -m 'Blind human codes'")

    human = {r["item_id"]: r for r in csv.DictReader(open(a.human_csv))}
    key = {r["item_id"]: r for r in csv.DictReader(open(a.key))}
    missing = set(key) - set(human)
    if missing:
        sys.exit(f"STOP: the export is missing {len(missing)} sampled responses: {sorted(missing)}")
    texts = {r["item_id"]: r["text"] for r in csv.DictReader(open(a.items))}

    items = []
    for iid, k in key.items():
        h, l = codeset(human[iid]["codes"]), codeset(k["final_codes"])
        if h != l:
            items.append({"item_id": iid, "item": k["item"], "timepoint": k["timepoint"], "text": texts[iid],
                          "human_codes": h, "llm_codes": l, "human_notes": human[iid].get("notes", "")})

    allcb = json.load(open(ROOT / "codebooks.json"))
    used = sorted({i["item"] for i in items})
    cbs = {u: {"question_text": allcb[u]["question_text"], "extra_rules": allcb[u].get("extra_rules"),
               "codes": [{f: c.get(f) for f in ("id", "tier", "category", "name", "description",
                                                  "do_not_apply_when", "distinguish_from")}
                         for c in allcb[u]["codes"]]} for u in used}
    data = {"set_id": "hv_review_2026", "title": "Human validation: disagreement review",
            "items": items, "codebooks": cbs}
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    html = (HERE / "review_tool_template.html").read_text().replace("/*__DATA__*/null", blob)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(html)
    print(f"{len(key)} sampled responses; {len(items)} have differing code sets.")
    print(f"Wrote {a.out}. Open it in a browser, review every card, export the CSV into review/ and commit it.")


if __name__ == "__main__":
    main()
