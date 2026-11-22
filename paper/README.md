# Paper (IEEE conference format)

Status: **full draft, revised after an external review** (Round 8). All sections written; the authors rewrite and
approve every section. The claims doc ("Final Paper: Claims and Results Draft") decides what the paper may claim; the
review's points and what changed are in `RESPONSE_TO_REVIEW.md`.

## Files

| File | What it is |
|---|---|
| `main.tex` | The paper. `\documentclass[conference]{IEEEtran}`, US letter (class default), two columns; margins, fonts and spacing are the class's own. `\longtrue` (default) adds Appendices A-G (per-policy testbed results, testbed sensitivity, model configurations, post hoc checks, conformal thresholds, cost model, registration record); `\longfalse` gives the main text only, and every `\appref{...}` then reads "the supplementary material". |
| `RESPONSE_TO_REVIEW.md` | Point-by-point response to the external review of the draft: what was done, where in the paper, and what the new analyses (Round 8, post hoc) found. |
| `numbers.tex` | **Generated, do not edit.** One `\newcommand` per reported number (a name ending in `CI` is its 95% interval), from the result CSVs and the code's constants (`v2/79_paper_numbers.py`). |
| `numbers_check.csv` | **Generated.** Each macro with its source file and row and, where the claims doc gives one, the doc's value and whether they agree. |
| `figures/fig1-fig5*.pdf` | **Generated** by `v2/81_paper_figures.py`: vector PDFs at 3.5 in (one column) or 7.16 in (two columns), all text 8 pt, colour-blind-safe colours with markers, line styles and hatching for grayscale. |
| `refs.bib` | References checked against their publisher records; status in `REFERENCES_STATUS.md`. |
| `IEEEtran.cls`, `IEEEtran.bst` | The official IEEE class (v1.8b) and BibTeX style, unmodified, from CTAN (LPPL 1.3). |

## Build

```
cd v2 && python 79_paper_numbers.py && python 81_paper_figures.py && python 80_paper_check.py
cd ../paper && pdflatex main && bibtex main && pdflatex main && pdflatex main
```

Overleaf: upload the folder (or `main.tex`, `numbers.tex`, `refs.bib`, the class and style files and `figures/`);
compiler pdfLaTeX. No LaTeX compiler is installed on the development machine, so the draft has been checked with
`v2/80_paper_check.py` only; the first compile may show minor LaTeX issues.

## Checks (`v2/80_paper_check.py`; P6 items that need no compiler)

Every number macro is defined; no hand-typed digits next to %, FA/h or pp; no wording from the claims doc's drop list
or Round 6 corrections; no local paths, user names or e-mail; figures and tables referred to before they appear, in
order; every citation in `refs.bib`. Manual: LaTeX errors and overfull boxes, page count, grayscale print.

## Length

About 5,400 words of main text (4,700 before the review), five figures and four tables: roughly 9 pages with
references, against a working target of 6, plus about 3 pages of appendices (five more tables). This is an estimate:
there is no compiler here. Cuts wait for the venue's page limit; `\longfalse` drops the appendices.

## Numbers that differ from the claims doc (CSV value used)

| Macro | CSV (used) | Claims doc | Why |
|---|---|---|---|
| `\hOneMeet`, `\hOneMeetCI` | 4.2 ms [1.4, 7.0] | 4.2 ms [1.4, 6.8] | the doc quotes the earlier call-level interval; the profile-level interval is [1.4, 7.0] |
| `\labelFreeMeetFA` | 11.6 FA/h | 11.7 FA/h | 11.646 rounds to 11.6 (hand rounding in the results document) |
