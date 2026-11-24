# Release checklist (code and artifact review)

Status on 2026-11-18. "Open" items need a decision by the team before the repository is made public.

| # | Item | Status | How to check |
|---|---|---|---|
| 1 | Licence for the code | Done (2026-11-20): MIT, in `LICENSE` and `benchmark/LICENSE`; copyright line names "the qoe-early-warning authors". Awaiting the co-author's confirmation. | `ls LICENSE` |
| 2 | Data licence | vcaml states no licence and the MMSys 2024 data have their own terms, so neither is redistributed. Both are cited, and each is fetched from its publisher. | README "Data" |
| 3 | Data-download script instead of shipped data | Done. `v2/download_data.py` fetches the vcaml in-lab archive and checks it against the SHA-256 of the archive used here (`22ab6356...d453`, 200,160,956 bytes). It then extracts the archive and builds the manifest; tested to give the same 893-call manifest. R2 reads the MMSys sample remotely; its list is `results/final/r2_mmsys/r2_mmsys_sample.csv`. | `python v2/download_data.py --dest <dir>` |
| 4 | Local paths and usernames removed from every tracked file | Done in the working tree: 398 files, all provenance or log files except one default in `v2/final_common.py`, now `~`. `qoe_common.provenance` writes home directories as `~`, so new result files stay clean. | `cd v2 && python scrub_paths.py --check` |
| 5 | Paths and names in the git history | **Open**: earlier commits still contain them. Removing them needs a history rewrite and a force push to every remote branch and tag (`final-results` would move), which cannot be undone. The alternative is to publish a fresh repository from the final tree. | `git log -p \| grep -ci users` |
| 6 | Private documents | Done. `docs/report/` (names and student IDs) and `manifest.csv` (absolute paths) are git-ignored and in no commit. | `git ls-files docs/report manifest.csv` (empty) |
| 7 | Commit author metadata | **Check**: the commits carry the authors' git name and e-mail. Decide whether that is acceptable for a public repository. | `git log --format='%an %ae' \| sort -u` |
| 8 | README for running everything | Done. Root `README.md`, section "Reproduce the final (v2) results": setup, download, `reproduce_final.sh`, tests. | read it |
| 9 | Pinned environment | Done. `requirements.txt` pins numpy, pandas, scikit-learn, scipy, joblib, matplotlib and torch (CPU), with Python 3.13. | `pip install -r requirements.txt` |
| 10 | One-command reproduction | Done. `v2/reproduce_final.sh` was verified bit-for-bit from a clean checkout (R6, tag `final-results`). Round 3 steps were added after the tag. | `bash reproduce_final.sh` |
| 11 | Tests | Done. 92 unit tests pass; the tests that use real calls are skipped without the data. | `python -m unittest discover -s tests` |
| 12 | Methods description | Done. `docs/METHODS_APPENDIX.md`. | |
| 13 | Main table generated, not hand-copied | Done. `v2/63_paper_table.py` writes `results/final/paper/table_main.tex`. | |
| 14 | Pre-registration trail | Done. `docs/FINAL_EXPERIMENTS_PROTOCOL.md`, each plan committed before its analysis; post hoc work is labelled. | `git log docs/FINAL_EXPERIMENTS_PROTOCOL.md` |
| 15 | Large or derived files | Score store, feature caches and receiver-series caches are not tracked; they are rebuilt by the scripts. | `git ls-files '*.pkl'` (empty) |
| 16 | Benchmark package (W4) | Built, not published. `benchmark/`: task definition, standalone scorer, `evaluate.py`, reference results for seven models (50 of 50 checks equal the paper's results), tests. Uses the same open licence decision (item 1). | `python -m unittest discover -s benchmark/tests` |
