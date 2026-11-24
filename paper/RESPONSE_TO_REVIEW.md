# Responses to the reviews of the paper draft

Three internal reviews of the draft: the first (21 November) is answered in the sections below "Review 1". The second
and third (24 November) were answered directly in the paper; the analyses they prompted and the paper changes are in
`docs/FINAL_EXPERIMENTS_RESULTS.md`, Round 9.

# Review 1

The review recommended a major revision (overall 8.2/10). It asked for few new experiments and more defensible
evidence and interpretation. This file lists each point, what we did, where it is in the paper, and what it changed.

Three new analyses (Y1-Y3) are **post hoc**. They were added after every other result had been seen, registered
before running (commit b0a5cfa), and reported with verdicts by their registered rules
(`docs/FINAL_EXPERIMENTS_RESULTS.md`, Round 8). No earlier result changed. Every number in the paper still comes from
`numbers.tex`, and the static checks pass.

## Headline outcome

- **Equal realised false-alarm rates.** The central claim survives the reviewer's main challenge. At 2, 5 and 10 FA/h,
  the model beats random alarms in Meet, Teams and on the testbed. At 10 FA/h the margins are +16.4 [6.5, 27.6],
  +12.7 [7.6, 17.8] and +14.0 [10.8, 17.1] pp.
- **Call age.** Call age alone does not explain the warning. Onsets do cluster by call age, but call age cannot pick
  which calls to alarm in.
  - In the short lab calls no call-age threshold meets the budget, so at equal rates it warns of no lab onset.
  - Thinned at random to 10 FA/h, call age would warn of about 2-3% of onsets.
- **Weaker claims, as requested.** The frame-rate wording, the testbed's status, the conformal bound and the RTP
  equivalence are now worded more weakly.

## Major points

| # | Review point | What we did | Where | Outcome |
|---|---|---|---|---|
| 1 | Baselines compared at different realised FA/h | Y1: each method's threshold set on its pooled test scores (oracle, retrospective); warned share at <= 2, 5, 10 FA/h; paired CIs. Table III's note now says the realised rates differ. | Sec. VI-A; App. D, Table VI | Model − random above 0 in all 9 cells. Model − rule: above 0 in Meet and on the testbed; Teams lab still not established (as before). RTP − IP/UDP: no difference. |
| 2 | Testbed is not an exact replication; quality label's timing | Called it a cross-dataset corroboration with an alternative endpoint throughout. Documented the score from the challenge paper (deep-learning models, reference-free and reference-based, mapping received streams to a MOS, highly correlated with crowdsourced ratings). Stated that its time resolution, smoothing and delay are undocumented, and that our checks bound label alignment, not the quality model's own timing. | Abstract, Sec. I, IV, VI-B, Table II | Wording only; the numbers are unchanged. |
| 3 | "Before visible degradation" overstates | Now "before the first sustained decline in received frame rate". Added that Teams lowers resolution before 32% of onsets and that the endpoint is not user-perceived quality (also in the limitations). | Abstract, Sec. I, VI-A, VII | Wording; enforced by the checker (drop list). |
| 4 | Conformal "guarantee" needs justification | New appendix states the loss, the risk (expected per-call alarm rate capped at 60/h), the unit (call), the assumption (exchangeability with unlabelled target calls, so no cross-application assumption), and why the pooled rate (19.8 FA/h) can exceed the budget. The per-call mean in Meet transfer was 7.2 [5.7, 8.7]. "Guaranteed" is removed from the text and Fig. 5. | Sec. V, VI-E, Fig. 5; App. E | Wording and documentation; no new run. |
| 5 | Do not claim a limit on predictability | Removed "limit in the signal rather than in the model". The text now says the tested (untuned) models did not overcome the limit and that a tuned or different model might. The capacity-drop result is restricted to sudden drops in the emulated set. | Abstract, Sec. I, VI-D, VIII | Wording; enforced by the checker. |
| 6 | False-alarm accounting | Defined alarms during degradation in Sec. III. Y2 reports all alarms, unmatched alarms (including during degradation) and false alarms per hour, plus precision three ways. | Sec. III, VII; App. D, Table VII | At 10 FA/h: Meet 16.5 alarms/h (11.2 unmatched), Teams 14.9 (8.9), testbed 15.0 (12.4). Credited / all alarms: 33.0%, 40.8%, 17.4%; with >= 3 s: 19.8%, 30.7%, 11.9%. |
| 7 | Call-age confounding; end-of-call handling | Y3: random forest on elapsed seconds only. Sec. III now states how the end of a call is scored and trained, and Y2 measures it. | Sec. III, V, VI-A; App. D | Registered verdict: **partly**. The registered comparison is above 0 only on the testbed (+10.2 [5.8, 14.4]); in the lab the call-age threshold cannot meet the budget and runs at 126 and 73 FA/h. At equal rates the model leads by +18.2, +14.4 and +13.7 pp. End of call: in the lab, false alarms are under-represented in the last 11 s; on the testbed slightly over-represented, and the rate without those seconds is 9.3 against 9.6 FA/h. |

## Minor points

| Review point | What we did |
|---|---|
| Abstract: "about 11.1% in both" | Now 11.1% (Meet) and 11.5% (Teams). |
| Abstract: counters "carry the whole signal" | Now "perform comparably to full packet captures". |
| Intro: RTP "< 5 pp in Teams" | Qualified by operating point and alignment. With a +2 s alignment RTP adds +6.6 [2.0, 10.7]; at 20 FA/h and h = 5 s it adds +7.9 [3.2, 12.7] (survives Holm). Both are restored in Sec. VI-C. |
| Nominal horizon vs realised lead | h is now the "nominal horizon"; Sec. III states that a credited alarm delivers between h − p and wmax − p seconds. |
| GRU and CUSUM configurations | App. C gives every model's settings, generated from the code. |
| Repository registration: hashes, dates, links | App. G: plan and result commits per analysis group, with dates and plan file names. The primary protocol is disclosed as frozen after exploratory runs under an earlier protocol on the same IP/UDP data. The checker verifies that every cited hash exists. |
| Table III: Meet rule CI [0.0, 0.0] | Note added: zero onsets credited in every draw makes the percentile interval degenerate; the exact binomial interval for 0 of 45 onsets is [0, 7.9]. |
| Table IV: "counters lose nothing" | Now "no statistically detectable loss". |
| Fig. 3: 23 Meet and 85 Teams calls | Inclusion rule stated: calls with an onset and at least five control seconds, i.e. 23 of 37 Meet and 85 of 87 Teams calls, so the figure describes calls with longer stretches of normal traffic. Excluded Teams calls are also shorter (median 49 against 57 s); in Meet the median lengths are equal (38 s). |
| Fig. 4: drops within 26 calls | The intervals resample calls, keeping each call's drops together; now stated in the text and caption. |
| Intervention analysis lacks detail | App. F: the equation and break-even cost per alarm. At q f = 0.25 the break-even is 0.65 (Meet) and 0.37 (Teams) degraded seconds per alarm; at most 2.08 and 1.18. |
| Informal notes in the bibliography | Removed from `refs.bib` (kept in `REFERENCES_STATUS.md`). Holm (1979) added. |
| Placeholder author block, stray "ail" | Fixed. `\\` followed by `[email]` was read as a spacing length; the placeholders are now braced. Real names and affiliation go in at submission. |

## Not done, and why

- **Publish the reproducibility repository.** Pushing or releasing needs the authors' approval. The paper still says
  the link is added at submission.
- **More models or a longer paper.** No new models, as the review advised. The main text grew from about 4,700 to
  5,400 words (+15%) after trimming. The detail is in Appendices C-G, which `\longfalse` removes; every appendix
  reference then reads "the supplementary material".
- **Validating the testbed quality model's timing.** Not possible with the released data; stated as a limitation.

## Still open for the authors

- **Venue and page limit.** The draft is roughly 9 pages with references, plus about 3 pages of appendices (an
  estimate; no local compiler). Cuts wait for the venue.
- **Related-work candidates (2024-2026).** Not cited yet; see `REFERENCES_STATUS.md`.
- **Holm (1979).** The details agree across two independent records, but the JSTOR page itself could not be opened.
- **Licences.** Confirmation of the MIT licence. Permission from the MMSys dataset authors to publish results on data
  with no stated licence. A co-author's confirmation before any use of the Purdue data.
