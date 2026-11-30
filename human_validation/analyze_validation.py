"""Analyze the human validation (manuscript Appendix H, "Analysis" and
"Effect on the principal conclusions").

Usage
-----
    python human_validation/analyze_validation.py coding/human_codes_<...>.csv review/review_decisions_<...>.csv

All outputs go to human_validation/results/:
    agreement_by_item.csv        exact matches and mean Jaccard, by item and source (random draws only)
    confusion_by_code.csv        per code: applied by LLM only / human only / both, and counts under each source
    verification_categories.csv  the same for the Item 21 categories used in the revised text
    review_summary.csv           disagreement-review verdicts and reasons, by item (random draws only)
    diagnostics.csv              the rare-code draws, one row each
    conclusions_claims.csv       per-claim detail for C1-C5
    conclusions.csv              decision-rule outcome for each of C1-C5
    appendix_tables.tex          LaTeX tables for the Appendix H results subsection
    summary.md                   plain-language summary of everything above

Conventions (as prespecified in Appendix H)
    * Results are counts with denominators; no intervals or tests.
    * Agreement, confusion and conclusions use the random draws only; the 4 rare-code
      draws are reported individually in diagnostics.csv.
    * Unanimous and adjudicated responses are reported separately, never pooled into
      a single accuracy figure.
    * Decision rules for C1-C5 (codes per conclusion are in conclusions.json):
        - a response "involves disagreement on" a conclusion if the human and LLM sets
          differ on at least one of the conclusion's codes;
        - rule (a): affected if the LLM set was judged not to fit (verdict "human" or
          "neither") in more than half of those responses;
        - rule (b): affected if at least 3/4 of those responses fall at one timepoint AND,
          for at least one pre-to-post claim, replacing the LLM set by the human set in the
          responses where the LLM set was judged not to fit would reduce or reverse the
          claimed change (for "neither", the human set is used as the best available
          correction; this is stated in the report);
        - rules apply only if at least 3 responses involve disagreement; otherwise the
          conclusion is "not testable at this sample size".
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
KEY = HERE / "sample" / "KEY_DO_NOT_OPEN" / "sample_key.csv"
OUT = HERE / "results"
ITEM_LABEL = {"verify_correctness": "Verification (21)", "workflow_steps": "Workflow (20)",
              "impact_describe": "Impact (22)", "demo_feedback": "Demo feedback (19)",
              "use_change": "Change in AI use (23)"}
ITEM_ORDER = list(ITEM_LABEL)
NOT_FIT = {"human", "neither"}


def codeset(s):
    return frozenset(c.strip() for c in (s or "").replace(",", ";").replace("|", ";").split(";") if c.strip())


def jaccard(a, b):
    return 1.0 if not (a | b) else len(a & b) / len(a | b)


def write_csv(name, rows, fields):
    with open(OUT / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main():
    global OUT
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("human_csv")
    ap.add_argument("review_csv")
    ap.add_argument("--key", default=str(KEY))
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args()
    OUT = Path(a.out)
    OUT.mkdir(parents=True, exist_ok=True)

    cbs = json.load(open(ROOT / "codebooks.json"))
    names = {(k, c["id"]): c["name"] for k, v in cbs.items() for c in v["codes"]}
    conf = json.load(open(HERE / "conclusions.json"))
    human = {r["item_id"]: r for r in csv.DictReader(open(a.human_csv))}
    review = {r["item_id"]: r for r in csv.DictReader(open(a.review_csv))}
    resp = []
    for k in csv.DictReader(open(a.key)):
        h, l = codeset(human[k["item_id"]]["codes"]), codeset(k["final_codes"])
        r = review.get(k["item_id"], {})
        if h != l and not r.get("verdict"):
            raise SystemExit(f"STOP: {k['item_id']} has differing code sets but no review decision.")
        resp.append({**k, "H": h, "L": l, "verdict": r.get("verdict", ""), "reason": r.get("reason", "")})
    rand = [x for x in resp if x["stratum"] == "random"]
    rare = [x for x in resp if x["stratum"] == "rare_code"]

    # 1. agreement by item and source
    agree = []
    for item in ITEM_ORDER:
        for src in ("unanimous", "adjudicated"):
            g = [x for x in rand if x["item"] == item and x["source"] == src]
            if g:
                agree.append({"item": ITEM_LABEL[item], "source": src, "n": len(g),
                              "exact_matches": sum(x["H"] == x["L"] for x in g),
                              "mean_jaccard": f"{sum(jaccard(x['H'], x['L']) for x in g) / len(g):.2f}"})
    write_csv("agreement_by_item.csv", agree, ["item", "source", "n", "exact_matches", "mean_jaccard"])

    # 2. confusion and prevalence by code
    confusion = []
    for item in ITEM_ORDER:
        g = [x for x in rand if x["item"] == item]
        for c in [c["id"] for c in cbs[item]["codes"]]:
            lo = sum(c in x["L"] and c not in x["H"] for x in g)
            ho = sum(c in x["H"] and c not in x["L"] for x in g)
            both = sum(c in x["H"] and c in x["L"] for x in g)
            if lo or ho or both:
                confusion.append({"item": ITEM_LABEL[item], "code": c, "name": names[(item, c)], "n_responses": len(g),
                                  "llm_only": lo, "human_only": ho, "both": both,
                                  "llm_count": lo + both, "human_count": ho + both})
    write_csv("confusion_by_code.csv", confusion,
              ["item", "code", "name", "n_responses", "llm_only", "human_only", "both", "llm_count", "human_count"])

    # 3. verification categories
    g = [x for x in rand if x["item"] == "verify_correctness"]
    vcat = []
    for cat, codes in conf["verification_categories"].items():
        hit = lambda s: bool(s & set(codes))
        vcat.append({"category": cat, "codes": ";".join(codes), "n_responses": len(g),
                     "llm_only": sum(hit(x["L"]) and not hit(x["H"]) for x in g),
                     "human_only": sum(hit(x["H"]) and not hit(x["L"]) for x in g),
                     "both": sum(hit(x["H"]) and hit(x["L"]) for x in g)})
    write_csv("verification_categories.csv", vcat, ["category", "codes", "n_responses", "llm_only", "human_only", "both"])

    # 4. review summary (random draws with differing sets)
    rev = []
    for item in ITEM_ORDER:
        d = [x for x in rand if x["item"] == item and x["H"] != x["L"]]
        v, r = Counter(x["verdict"] for x in d), Counter(x["reason"] for x in d)
        rev.append({"item": ITEM_LABEL[item], "n_disagreements": len(d),
                    "verdict_human": v["human"], "verdict_llm": v["llm"], "verdict_both": v["both"],
                    "verdict_neither": v["neither"], "reason_ambiguous": r["ambiguous"],
                    "reason_codebook_gap": r["codebook_gap"], "reason_misapplication": r["misapplication"]})
    write_csv("review_summary.csv", rev, list(rev[0]))

    # 5. diagnostics
    diag = [{"item_id": x["item_id"], "timepoint": x["timepoint"], "rare_codes_present": x["rare_codes_present"],
             "human_codes": ";".join(sorted(x["H"])), "llm_codes": ";".join(sorted(x["L"])),
             "exact_match": int(x["H"] == x["L"]), "verdict": x["verdict"], "reason": x["reason"]} for x in rare]
    write_csv("diagnostics.csv", diag, ["item_id", "timepoint", "rare_codes_present", "human_codes", "llm_codes",
                                         "exact_match", "verdict", "reason"])

    # 6. conclusions
    claim_rows, concl_rows = [], []
    for C in conf["conclusions"]:
        g = [x for x in rand if x["item"] == C["item"]]
        allc = set().union(*[set(cl["codes"]) for cl in C["claims"]])
        dis = [x for x in g if (x["H"] ^ x["L"]) & allc]
        nf = [x for x in dis if x["verdict"] in NOT_FIT]
        tp = Counter(x["timepoint"] for x in dis)
        conc = max(tp.values()) / len(dis) if dis else 0
        directional_hit = False
        for cl in C["claims"]:
            G = set(cl["codes"])
            has = lambda s: int(bool(s & G))
            cnt = lambda key: {t: sum(has(x[key]) for x in g if x["timepoint"] == t) for t in ("pre", "post")}
            lc, hc = cnt("L"), cnt("H")
            effect = sum((has(x["H"]) - has(x["L"])) * (1 if x["timepoint"] == "post" else -1) for x in nf)
            reduces = ""
            if cl["direction"] in ("rise", "fall"):
                sign = 1 if cl["direction"] == "rise" else -1
                reduces = "yes" if effect * sign < 0 else "no"
                directional_hit |= reduces == "yes"
            claim_rows.append({"conclusion": C["id"], "claim": cl["text"], "codes": ";".join(cl["codes"]),
                               "direction": cl["direction"], "llm_pre": lc["pre"], "llm_post": lc["post"],
                               "human_pre": hc["pre"], "human_post": hc["post"],
                               "correction_effect_on_post_minus_pre": effect if cl["direction"] != "static" else "",
                               "correction_reduces_or_reverses": reduces})
        if len(dis) < 3:
            outcome, why = "not testable at this sample size", f"{len(dis)} disagreement(s) (< 3)"
        else:
            ra = len(nf) / len(dis) > 0.5
            rb = conc >= 0.75 and directional_hit
            outcome = "affected" if (ra or rb) else "not affected by human review"
            why = "; ".join(filter(None, [f"rule (a): LLM set judged not to fit in {len(nf)}/{len(dis)}" if ra else "",
                                          f"rule (b): {max(tp.values())}/{len(dis)} at one timepoint and a correction reduces a claimed change" if rb else ""])) \
                  or f"LLM set judged not to fit in {len(nf)}/{len(dis)}; timepoint concentration {max(tp.values())}/{len(dis)}"
        concl_rows.append({"conclusion": C["id"], "label": C["label"], "n_sampled": len(g),
                           "n_disagreements_on_codes": len(dis), "n_llm_set_not_fit": len(nf),
                           "pre": tp["pre"], "post": tp["post"], "outcome": outcome, "basis": why})
    write_csv("conclusions_claims.csv", claim_rows, list(claim_rows[0]))
    write_csv("conclusions.csv", concl_rows, list(concl_rows[0]))

    # 7. LaTeX tables and summary
    tex = ["% Generated by human_validation/analyze_validation.py -- do not edit by hand.",
           "\\begin{table}[h!]\n\\centering\n\\small\\color{bothedits}",
           "\\caption{Agreement between the human coder and the final LLM coding, random draws only. Exact matches are responses with identical code sets; mean Jaccard is defined in Appendix~\\ref{apx:llm_coding}.}",
           "\\label{tab:hv_agreement}\n\\begin{tabular}{llrrr}\n\\toprule\nItem & Source & $n$ & Exact matches & Mean Jaccard \\\\\n\\midrule"]
    tex += [f"{r['item']} & {r['source']} & {r['n']} & {r['exact_matches']} & {r['mean_jaccard']} \\\\" for r in agree]
    tex += ["\\bottomrule\n\\end{tabular}\n\\end{table}\n",
            "\\begin{table}[h!]\n\\centering\n\\small\\color{bothedits}",
            "\\caption{Effect of human review on the principal conclusions (decision rules in Appendix~\\ref{apx:human_validation}).}",
            "\\label{tab:hv_conclusions}\n\\begin{tabular}{p{0.24\\textwidth}rrp{0.36\\textwidth}}\n\\toprule\nConclusion & Disagreements & LLM set not fit & Outcome \\\\\n\\midrule"]
    tex += [f"{r['conclusion']}, {r['label']} & {r['n_disagreements_on_codes']} & {r['n_llm_set_not_fit']} & {r['outcome']} \\\\" for r in concl_rows]
    tex += ["\\bottomrule\n\\end{tabular}\n\\end{table}"]
    (OUT / "appendix_tables.tex").write_text("\n".join(tex) + "\n")

    n_rand, n_exact = len(rand), sum(x["H"] == x["L"] for x in rand)
    md = ["# Human validation: results summary", "",
          f"Generated by `analyze_validation.py` from `{Path(a.human_csv).name}` and `{Path(a.review_csv).name}`.", "",
          f"- Random draws: {n_rand}; identical code sets: {n_exact} of {n_rand}.",
          f"- Rare-code diagnostic draws: {len(rare)} (see diagnostics.csv).", "",
          "## Agreement by item", "", "| Item | Source | n | Exact | Mean Jaccard |", "|---|---|---|---|---|"]
    md += [f"| {r['item']} | {r['source']} | {r['n']} | {r['exact_matches']} | {r['mean_jaccard']} |" for r in agree]
    md += ["", "## Disagreement review (random draws)", "",
           "| Item | Disagreements | Human better | LLM better | Both OK | Neither | Ambiguous | Codebook gap | Misapplication |",
           "|---|---|---|---|---|---|---|---|---|"]
    md += [f"| {r['item']} | {r['n_disagreements']} | {r['verdict_human']} | {r['verdict_llm']} | {r['verdict_both']} | "
           f"{r['verdict_neither']} | {r['reason_ambiguous']} | {r['reason_codebook_gap']} | {r['reason_misapplication']} |" for r in rev]
    md += ["", "## Principal conclusions", "", "| Conclusion | Disagreements | LLM set not fit | Outcome | Basis |", "|---|---|---|---|---|"]
    md += [f"| {r['conclusion']} {r['label']} | {r['n_disagreements_on_codes']} | {r['n_llm_set_not_fit']} | {r['outcome']} | {r['basis']} |" for r in concl_rows]
    (OUT / "summary.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
