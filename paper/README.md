# Paper (IEEE conference format)

Status: **outline, checkpoint 1** (Round 7, P5 step 1). Headings, planned content per subsection with the claims it
uses, figure and table placeholders with planned captions. Tables II and III are already built from generated numbers.
No prose yet. The claims doc ("Final Paper: Claims and Results Draft") decides what the paper may claim.

## Files

| File | What it is |
|---|---|
| `main.tex` | The paper. `\documentclass[conference]{IEEEtran}`, US letter (class default), two columns; margins, fonts and spacing are the class's own. |
| `numbers.tex` | **Generated, do not edit.** One `\newcommand` per reported number (a name ending in `CI` is its 95% interval). Written by `v2/79_paper_numbers.py` from the result CSVs and from the constants in the code. |
| `numbers_check.csv` | **Generated.** Each macro with its source file and row, and the value in the claims doc where the doc gives one, with agreement. |
| `refs.bib` | References. Only entries checked against the publisher record are listed; status in `REFERENCES_STATUS.md`. |
| `IEEEtran.cls`, `IEEEtran.bst` | The official IEEE class (v1.8b) and BibTeX style (v1.14), unmodified, from CTAN (LPPL 1.3). |

## Build

```
cd v2 && python 79_paper_numbers.py && python 80_paper_check.py      # numbers, then the static checks
cd ../paper && pdflatex main && bibtex main && pdflatex main && pdflatex main
```

Overleaf works too (upload the folder; it has IEEEtran). No LaTeX compiler is installed on the development machine
yet, so the outline has not been compiled; `80_paper_check.py` covers what can be checked without one.

## Rules the scripts enforce (`v2/80_paper_check.py`)

1. Every number macro used is defined in `numbers.tex`.
2. No hand-typed digits next to %, FA/h or pp ("95% CI" and "90% CI" excepted).
3. No wording from the claims doc's "claims to drop or avoid" table or its Round 6 corrections.
4. No local paths, user names or e-mail addresses.
5. Every figure and table is referred to before it appears, in order.
6. Every citation key is in `refs.bib`.

Still manual (P6 checklist): no LaTeX errors or overfull boxes, page target, grayscale print check, every claim
against the claims doc's wording.

## Numbers that differ from the claims doc

`79_paper_numbers.py` compares 171 values with the claims doc. Two differ; the CSV value is used:

| Macro | CSV (used) | Claims doc | Why |
|---|---|---|---|
| `\hOneMeet`, `\hOneMeetCI` | 4.2 ms [1.4, 7.0] | 4.2 ms [1.4, 6.8] | the doc quotes the earlier call-level interval (B = 1000); the profile-level interval (B = 2000) the doc says it uses is [1.4, 7.0] |
| `\labelFreeMeetFA` | 11.6 FA/h | 11.7 FA/h | 11.646 rounds to 11.6; the results document also says 11.7 (hand rounding) |

## Figures: audit of `results/final/figures/` against the IEEE rules

| Figure in the paper | Source | Size now | Needed | Fonts now | Action |
|---|---|---|---|---|---|
| Fig. 1 observer and timeline | new | | 3.5 in | | draw (TikZ or matplotlib) |
| Fig. 2 operating curve | fig1 | 7.2 x 2.9 in, 2 panels | 3.5 in | 7-8.5 pt | one-column layout |
| Fig. 3 event study | fig2 | 7.2 x 2.4 in | 7.16 in | 7-8.5 pt | width, fonts >= 8 pt |
| Fig. 4 capacity-drop timeline | new (R2) | | 3.5 in | | needs one call's 60 ms series re-read from the public archive |
| Fig. 5 transfer and calibration | fig6 | 7.2 x 4.6 in | 7.16 in | 7-8.5 pt | width, fonts |
| Fig. 6 example timelines (optional) | fig4 | 7.2 x 6.0 in | 7.16 in | 6-8.5 pt | fonts (annotations at 6 pt) |

Common fixes: two-column figures are 0.04 in too wide (7.2 vs 7.16 in); legends (7.5 pt), notes (7 pt) and
annotations (6 pt) are below 8 pt; the explanatory notes printed inside the figures move to the captions. Colours are
blue/orange/green/yellow/grey with distinct markers and line styles; the grayscale check is still to do. Plan: a
`--paper` mode in `v2/59_figures.py` that writes `paper/figures/` at 3.5 or 7.16 in with all text >= 8 pt, leaving
`results/final/figures/` unchanged (they regenerate byte for byte).
