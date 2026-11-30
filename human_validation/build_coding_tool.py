"""Build a standalone, offline HTML coding tool from an items CSV.

Usage: python build_coding_tool.py ITEMS_CSV OUT_HTML --set-id ID --title TITLE [--no-compare]

ITEMS_CSV columns: item_id, item, text   (item = codebooks.json key)
The output contains response text and codebooks only -- never machine codes,
QualIDs or adjudication source -- so it is safe to hand to the blind coder.
"""
import argparse, csv, json, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
KEEP = ("question_text", "selection", "min_codes", "exclusive_codes", "tier_rules", "extra_rules")
CODE_KEYS = ("id", "tier", "category", "name", "description", "do_not_apply_when", "distinguish_from", "examples")
FORBIDDEN = ("final_codes", "QualID", "adjudicated", "unanimous")

def clean(s):
    return re.sub(r"(_x000D_|\r)", "", s).strip()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("items_csv"); ap.add_argument("out_html")
    ap.add_argument("--set-id", required=True); ap.add_argument("--title", required=True)
    ap.add_argument("--no-compare", action="store_true",
                    help="hide the in-tool 'compare with AI codes' option (used for the validation sample)")
    a = ap.parse_args()
    items = [{"item_id": r["item_id"], "item": r["item"], "text": clean(r["text"])}
             for r in csv.DictReader(open(a.items_csv))]
    allcb = json.load(open(ROOT / "codebooks.json"))
    used = sorted({i["item"] for i in items})
    cbs = {k: {**{f: allcb[k].get(f) for f in KEEP},
               "codes": [{f: c.get(f) for f in CODE_KEYS} for c in allcb[k]["codes"]]} for k in used}
    data = {"set_id": a.set_id, "title": a.title, "items": items, "codebooks": cbs, "no_compare": a.no_compare}
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    for word in FORBIDDEN:
        assert word not in blob, f"leak check failed: '{word}' found in tool data"
    html = (HERE / "coding_tool_template.html").read_text().replace("/*__DATA__*/null", blob)
    Path(a.out_html).write_text(html)
    print(f"wrote {a.out_html}: {len(items)} items, codebooks: {', '.join(used)}")

if __name__ == "__main__":
    main()
