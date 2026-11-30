"""Draw a small PILOT set for trying the coding tool (not the validation sample).

Pilot items are written to pilot_items.csv (text only, no labels) and the
answer key to pilot_key.csv (keep away from the coder). Pilot QualIDs must be
excluded from the real validation draw.

Responses quoted as codebook examples are excluded: the coder would otherwise
see the intended code next to the response.
"""
import csv, json, random, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ITEM, COLUMN, N, SEED = "use_change", "txt_ai_use_change_post", 8, 20261028

norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())

def example_texts(item):
    cb = json.load(open(ROOT / "codebooks.json"))[item]
    ex = [norm(e) for c in cb["codes"] for e in re.findall(r'"([^"]+)"', c.get("examples", ""))]
    return [e for e in ex if len(e) > 15]

def main():
    ex = example_texts(ITEM)
    rows = [r for r in csv.DictReader(open(ROOT / "results/final_codes.csv")) if r["column"] == COLUMN]
    eligible = [r for r in rows if r["text"].strip() and not any(e[:40] in norm(r["text"]) for e in ex)]
    rng = random.Random(SEED)
    picked = []
    for src in ("unanimous", "adjudicated"):
        pool = sorted([r for r in eligible if r["source"] == src], key=lambda r: r["QualID"])
        picked += rng.sample(pool, N // 2)
    rng.shuffle(picked)
    out = Path(__file__).resolve().parent
    with open(out / "pilot_items.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["item_id", "item", "text"])
        for i, r in enumerate(picked, 1):
            w.writerow([f"P{i:02d}", ITEM, r["text"]])
    with open(out / "pilot_key.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["item_id", "QualID", "column", "source", "final_codes"])
        for i, r in enumerate(picked, 1):
            w.writerow([f"P{i:02d}", r["QualID"], r["column"], r["source"], r["final_codes"]])
    print(f"{len(rows)} responses, {len(eligible)} eligible, drew {len(picked)} (seed {SEED})")

if __name__ == "__main__":
    main()
