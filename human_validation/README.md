# Human validation of the LLM coding

This folder contains everything used to check the LLM coding of the free-text survey items (Items 19–23) against human coding. The check responds to the Academic Editor (point 3) and Reviewer 2 (Major issue 2) in the first-round review of the manuscript at *PLOS One*. Appendix H of the manuscript gives the prespecified plan; this README explains how it is carried out and where every file comes from.

**In short:** a single coder (the senior author) codes a stratified sample of 50 responses without seeing the machine codes. The coded export is committed to this repository *before* the machine codes are opened. The coder then reviews each disagreement and records which code set fits the codebook better and why. A script turns all of this into the tables reported in Appendix H.

---

## Design at a glance

| | |
|---|---|
| **Labels under test** | `final_codes` in `../results/final_codes.csv` (final adjudicated LLM coding; not rerun, codebooks not edited) |
| **Sample** | 50 responses: verification 20 (16 random + 4 rare-code), workflow 8, impact 8, demo feedback 7, change in AI use 7; stratified by item, timepoint and unanimous/adjudicated |
| **Frame exclusions** | blank responses; responses quoted as codebook examples; pilot responses; 7 responses whose machine codes were shown in a test preview of the review page while the tools were built (`exposed_in_testing.csv`) |
| **Seed** | 20261110 |
| **Coder** | one coder (senior author, codebook author); blind to machine codes during coding |
| **Disagreement review** | after unblinding; not blind; verdict (human / LLM / both / neither) and reason (ambiguous / codebook gap / misapplication) |
| **Reporting** | counts with denominators, separately for unanimous and adjudicated responses; no intervals or tests |
| **Conclusions tested** | C1–C5 in `conclusions.json`, with the decision rules in `analyze_validation.py` |

## Workflow

Each step leaves a file in the repository, so the git history shows the order in which they happened.

| Step | Who | Command / action | Output (committed) |
|---|---|---|---|
| 0. Pilot (done Oct 28, 2026) | coder | `pilot/draw_pilot.py`, coded 3 of 8 pilot responses | `pilot/` |
| 1. Freeze the plan | coder | `python human_validation/freeze.py --plan <path to Appendix H .tex>`; commit and push (the commit is the timestamp) | `FREEZE.json`, `plan/human_validation_plan_FROZEN.tex` |
| 2. Draw the sample | script | `python human_validation/draw_sample.py` | `sample/sample_items.csv`, `sample/KEY_DO_NOT_OPEN/sample_key.csv` |
| 3. Build the coding tool | script | `python human_validation/build_coding_tool.py human_validation/sample/sample_items.csv human_validation/coding/coding_tool.html --set-id hv2026 --title "Human validation sample" --no-compare` | `coding/coding_tool.html` |
| 4. **Code blind** | coder | open `coding/coding_tool.html` in a browser, code all 50, export the CSV into `coding/` | `coding/human_codes_hv2026_<initials>_<time>.csv` |
| 5. **Commit the export** | coder | `git add human_validation/coding && git commit -m "Blind human codes"` | the commit is the record that coding preceded unblinding |
| 6. Build the review page | script | `python human_validation/make_review_tool.py human_validation/coding/human_codes_<...>.csv` (refuses to run unless step 5 is done) | `review/review_tool.html` |
| 7. **Review disagreements** | coder | open `review/review_tool.html`, decide each card, export the CSV into `review/` and commit it | `review/review_decisions_<...>.csv` |
| 8. Analyze | script | `python human_validation/analyze_validation.py human_validation/coding/human_codes_<...>.csv human_validation/review/review_decisions_<...>.csv` | `results/` (CSVs, `appendix_tables.tex`, `summary.md`) |

Run all commands from the repository root.

### Using the coding tool (step 4)

* It is a single offline HTML file; open it in any browser. Nothing is sent anywhere.
* It shows the question, the response and the codebook. Machine codes, respondent IDs, the timepoint and the unanimous/adjudicated label are not included in the file (`build_coding_tool.py` checks this before writing it).
* Tick codes with the mouse or the key shown on each code; **Enter** moves on. Highlighting the supporting words is optional.
* The tool enforces the same validity rules the LLMs had to follow (minimum codes, standalone codes, one Tier 1 code for tiered codebooks, a note when an "Other" code is used).
* **Save progress** downloads a `.json` file; reopen the tool and choose "Resume from a saved progress file" to continue later.
* When all 50 are coded, **Review all → Export results (CSV)**. Move the CSV into `human_validation/coding/` and commit it (step 5) before doing anything else.

### Using the review page (step 7)

* One card per response where the two code sets differ. Your codes are blue, the LLM's purple; codes found in only one set are marked "only here". The codebook entries for every code involved are shown underneath.
* Record which set fits the **codebook text** better, and the main reason they differ. Neither set is edited.
* **Save progress** and **Export decisions (CSV)** work as in the coding tool.

## Files

| File | Purpose |
|---|---|
| `freeze.py` | Copies the plan, records SHA-256 hashes of every file below plus the data, writes `FREEZE.json` |
| `draw_sample.py` | Builds the frame and draws the sample (`--dry-run` prints frame sizes without drawing) |
| `build_coding_tool.py`, `coding_tool_template.html` | Builds the blind, offline coding page from `sample_items.csv` and `codebooks.json` |
| `make_review_tool.py`, `review_tool_template.html` | Builds the disagreement-review page; checks the blind export is committed first |
| `analyze_validation.py` | Produces every result table in Appendix H |
| `conclusions.json` | Codes behind each principal conclusion (C1–C5) and the Item 21 categories |
| `exposed_in_testing.csv` | Responses whose machine codes were displayed during tool testing; excluded from the frame |
| `pilot/` | Pilot draw (8 responses to Item 23, seed 20261028), used only to test the tool; excluded from the sample |
| `sample/` | The drawn sample; `KEY_DO_NOT_OPEN/` holds the machine codes and provenance |
| `coding/` | The coding page and the blind export |
| `review/` | The review page and the review decisions |
| `results/` | Analysis outputs |

## Analysis rules (summary of `analyze_validation.py`)

* Agreement, confusion and the conclusion checks use the 46 random draws. The 4 rare-code draws are listed individually in `results/diagnostics.csv`.
* **Agreement:** exact matches (identical code sets) and mean Jaccard similarity, per item, separately for unanimous and adjudicated responses.
* **Confusion:** for each code, how often only the LLM applied it, only the human applied it, or both did; Item 21 is also summarized by the categories used in the revised manuscript.
* **Conclusions C1–C5:** a conclusion is *affected* if, among responses where the two sets differ on its codes, (a) the LLM set was judged not to fit (verdict "human" or "neither") in more than half, or (b) at least three quarters fall at one timepoint **and** replacing the LLM set by the human set where the LLM set was judged not to fit would shrink or reverse a claimed pre-to-post change. With fewer than 3 such responses the conclusion is *not testable at this sample size*. For "neither", the human set is used as the best available correction.

## Privacy

Responses are identified by `QualID`, the same de-identified identifier used in the deposited qualitative file and in `results/final_codes.csv`. Nothing in this folder links free text to grades or to the quantitative file.
