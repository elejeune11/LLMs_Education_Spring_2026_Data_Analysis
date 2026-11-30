"""Draw the prespecified human-validation sample (manuscript Appendix H).

Usage
-----
    python human_validation/draw_sample.py --dry-run   # print frame sizes only; draws nothing
    python human_validation/draw_sample.py             # draw the sample (only after the plan is frozen)

What it does
------------
1. Builds the sampling frame from results/final_codes.csv for the eight
   item-timepoint columns, excluding
     (i)   blank responses,
     (ii)  responses quoted as examples in codebooks.json (the coder would see the
           intended code next to the response), and
     (iii) pilot responses (QualID + column pairs listed in pilot/pilot_key.csv and
           pilot/pilot3_key.csv; pilot3 is the subset of the pilot coded on Oct 28, 2026), and
     (iv)  responses whose machine codes were shown in a test preview of the
           review page while the tools were being built (exposed_in_testing.csv).
2. Draws the random sample within each item x timepoint x source stratum using
   the allocation in ALLOCATION below (Appendix H, Table "Sampling frame and
   allocation"). Each stratum is sorted by QualID before drawing, so the draw
   depends only on the seed.
3. For verification (Item 21) only, draws 2 further "rare-code" responses per
   timepoint from frame responses (not already drawn) that contain at least one
   rare code (a code appearing in the final codes of <= RARE_MAX frame responses
   at that timepoint). These are diagnostic cases, reported separately.
4. Writes two files:
     sample/sample_items.csv               -> what the coder sees (opaque id, item, text)
     sample/KEY_DO_NOT_OPEN/sample_key.csv -> machine codes and provenance
   The coder must not open the key until their coded export has been committed.

Item order in sample_items.csv: items are grouped in blocks (verification
first, then workflow, impact, demo feedback, change in AI use); within each
block, pre and post responses are mixed and shuffled with the same seed.
"""
import argparse
import csv
import json
import random
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SEED = 20261110
RARE_MAX = 5          # a code is "rare" at a timepoint if it appears in <= 5 frame responses
RARE_PER_TP = 2       # rare-code draws per timepoint (verification only)

# (codebook key, column) -> {source: n}
ALLOCATION = {
    ("verify_correctness", "txt_ai_verify_correctness_pre"):  {"unanimous": 4, "adjudicated": 4},
    ("verify_correctness", "txt_ai_verify_correctness_post"): {"unanimous": 4, "adjudicated": 4},
    ("workflow_steps", "txt_ai_workflow_steps_pre"):          {"unanimous": 2, "adjudicated": 2},
    ("workflow_steps", "txt_ai_workflow_steps_post"):         {"unanimous": 2, "adjudicated": 2},
    ("impact_describe", "txt_ai_impact_describe_pre"):        {"unanimous": 2, "adjudicated": 2},
    ("impact_describe", "txt_ai_impact_describe_post"):       {"unanimous": 2, "adjudicated": 2},
    ("demo_feedback", "txt_ai_demo_feedback_post"):           {"unanimous": 4, "adjudicated": 3},
    ("use_change", "txt_ai_use_change_post"):                 {"unanimous": 4, "adjudicated": 3},
}
BLOCK_ORDER = ["verify_correctness", "workflow_steps", "impact_describe", "demo_feedback", "use_change"]
PREFIX = {"verify_correctness": "V", "workflow_steps": "W", "impact_describe": "I",
          "demo_feedback": "D", "use_change": "U"}
PILOT_KEYS = [HERE / "pilot" / "pilot_key.csv", HERE / "pilot" / "pilot3_key.csv"]
EXPOSED = HERE / "exposed_in_testing.csv"


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def example_texts(codebooks, item):
    """Quoted example responses in a codebook, normalized (same rule as draw_pilot.py)."""
    ex = [norm(e) for c in codebooks[item]["codes"]
          for e in re.findall(r'"([^"]+)"', c.get("examples") or "")]
    return [e for e in ex if len(e) > 15]


def timepoint(column):
    return "pre" if column.endswith("_pre") else "post"


def build_frame():
    codebooks = json.load(open(ROOT / "codebooks.json"))
    rows = list(csv.DictReader(open(ROOT / "results" / "final_codes.csv")))
    pilot = {(r["QualID"], r["column"]) for p in PILOT_KEYS if p.exists() for r in csv.DictReader(open(p))}
    exposed = {(r["QualID"], r["column"]) for r in csv.DictReader(open(EXPOSED))} if EXPOSED.exists() else set()
    frame, excluded = {}, Counter()
    for (item, col) in ALLOCATION:
        ex = example_texts(codebooks, item)
        kept = []
        for r in rows:
            if r["column"] != col:
                continue
            if not r["text"].strip():
                excluded[(col, "blank")] += 1
            elif any(e[:40] in norm(r["text"]) for e in ex):
                excluded[(col, "codebook example")] += 1
            elif (r["QualID"], r["column"]) in pilot:
                excluded[(col, "pilot")] += 1
            elif (r["QualID"], r["column"]) in exposed:
                excluded[(col, "exposed in testing")] += 1
            else:
                kept.append(r)
        frame[(item, col)] = kept
    return frame, excluded


def rare_codes(frame_rows):
    counts = Counter(c for r in frame_rows for c in r["final_codes"].split(";") if c)
    return {c for c, n in counts.items() if n <= RARE_MAX}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dry-run", action="store_true", help="print frame sizes and exit without drawing")
    ap.add_argument("--out-dir", default=str(HERE / "sample"), help="testing only")
    ap.add_argument("--seed", type=int, default=SEED, help="testing only; the prespecified seed is 20261110")
    a = ap.parse_args()
    out = Path(a.out_dir)
    if not a.dry_run and a.seed == SEED and out == HERE / "sample" and (out / "sample_items.csv").exists():
        raise SystemExit("STOP: the sample has already been drawn (sample/sample_items.csv exists).")

    frame, excluded = build_frame()
    print(f"Sampling frame (seed {a.seed}); unanimous / adjudicated after exclusions:")
    for (item, col), rows in frame.items():
        n = Counter(r["source"] for r in rows)
        ex = ", ".join(f"{k}: {v}" for (c, k), v in excluded.items() if c == col)
        print(f"  {col:34s} {n['unanimous']:3d} / {n['adjudicated']:3d}   (excluded -> {ex})")
    if a.dry_run:
        return

    rng = random.Random(a.seed)
    drawn = []  # dicts with provenance
    for (item, col), alloc in ALLOCATION.items():
        for src, k in alloc.items():
            pool = sorted([r for r in frame[(item, col)] if r["source"] == src], key=lambda r: int(r["QualID"]))
            for r in rng.sample(pool, k):
                drawn.append({**r, "item": item, "timepoint": timepoint(col), "stratum": "random"})
        if item == "verify_correctness":
            rare = rare_codes(frame[(item, col)])
            taken = {d["QualID"] for d in drawn if d["column"] == col}
            pool = sorted([r for r in frame[(item, col)]
                           if r["QualID"] not in taken and set(r["final_codes"].split(";")) & rare],
                          key=lambda r: int(r["QualID"]))
            for r in rng.sample(pool, RARE_PER_TP):
                drawn.append({**r, "item": item, "timepoint": timepoint(col), "stratum": "rare_code",
                              "rare_codes_present": ";".join(sorted(set(r["final_codes"].split(";")) & rare))})

    ordered = []
    for item in BLOCK_ORDER:
        block = [d for d in drawn if d["item"] == item]
        rng.shuffle(block)
        for k, d in enumerate(block, 1):
            d["item_id"] = f"{PREFIX[item]}{k:02d}"
        ordered += block

    (out / "KEY_DO_NOT_OPEN").mkdir(parents=True, exist_ok=True)
    with open(out / "sample_items.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "item", "text"])
        for d in ordered:
            w.writerow([d["item_id"], d["item"], d["text"]])
    with open(out / "KEY_DO_NOT_OPEN" / "sample_key.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item_id", "item", "QualID", "column", "timepoint", "source", "stratum",
                    "rare_codes_present", "final_codes", "llm_flag_for_review"])
        for d in ordered:
            w.writerow([d["item_id"], d["item"], d["QualID"], d["column"], d["timepoint"], d["source"],
                        d["stratum"], d.get("rare_codes_present", ""), d["final_codes"], d["flag_for_review"]])
    print(f"\nDrew {len(ordered)} responses "
          f"({sum(d['stratum'] == 'random' for d in ordered)} random, "
          f"{sum(d['stratum'] == 'rare_code' for d in ordered)} rare-code).")
    print(f"Wrote {out / 'sample_items.csv'} and {out / 'KEY_DO_NOT_OPEN' / 'sample_key.csv'}")


if __name__ == "__main__":
    main()
