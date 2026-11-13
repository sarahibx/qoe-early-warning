# Plan for the remaining work

Reference plan for finishing the study after the main grid. The frozen protocol is
[`v2/PROTOCOL_V2.md`](../v2/PROTOCOL_V2.md); this plan only fixes how its remaining steps are carried out. Anything
added beyond the protocol is labelled **exploratory** here and in every report. Last updated 2026-11-12.

## 1. Where we are

| Protocol step | Status | Output |
|---|---|---|
| 0. Pilot (Meet, draw 0, both settings) | done (scratch) | `v2/scratch/pilot/` |
| 1. IP/UDP main grid (3 apps × h 1/3/5 × 5 draws) | **done** | `v2/results/main/` |
| 2. RTP main grid | **done** | `v2/results/main/settings_summary.csv`, `settings_pairwise.csv` |
| 3. Feature-family ablation (Meet, Teams, both settings) | **done** | `v2/results/ablation/ablation.csv` |
| 4. Transfer Meet ↔ Teams, IP/UDP | **done** | `v2/results/transfer/transfer.csv` |
| 5. Sensitivity: decoded label, `--wmax 5`, label shift 0 / +2 | to do | `v2/results/sensitivity/` |
| 6. Analyses: H1, timelines, label–network disagreement, trade-off, delivered warning, Webex | **done** | `v2/results/main/`, `v2/results/analysis/` (`40_small_analyses.py`) |
| Exploratory: onset state before alarms (abrupt vs gradual) | done | `v2/results/main/pre_onset_state.csv` |

Every learned result so far passes two reproduction checks:
- the timeline and ablation scripts recompute the main-grid random forest and get identical counts;
- in the RTP ablation, the model with the RTP block dropped equals the IP/UDP model in all 10 draws.

### Answers so far (primary endpoint: share warned ≥ 3 s, random forest, h = 1, 10 FA/h)

- **Signal vs chance:** the model beats random alarms at the same budget for Meet and Teams at every horizon.
- **H1:** supported for Meet and Teams. Webex is descriptive.
- **H2:** supported for Meet. Not established for Teams (CI includes 0).
- **H3:** no detectable added value of RTP for either app.
- **Ablation:** no single family is necessary. The trained model relies on rate and inter-arrival features (IP/UDP)
  and on RTP frame features (RTP). RTP loss/order contributes nothing.
- **Transfer:** does not transfer in either direction at the primary operating point.
  - Meet: 3.1% vs 20.4% in-app, −17.3 pts [−27.9, −8.4].
  - Teams: 3.8% vs 12.4%, −8.6 pts [−13.0, −4.7].
  - The main reason is threshold calibration. A threshold set on the source app reaches only ~2.5–3 FA/h on the
    target at fa10, while the valF1 threshold set on Teams reaches 80 FA/h on Meet. F1 falls in every transfer
    case.
  - Pooling helps Teams (+3.9 pts [1.8, 6.3], at a slightly higher reached rate of 12.5 FA/h) and hurts Meet
    (−8.4 pts [−16.6, −1.8], at 5.0 FA/h).
  - A matched-FA comparison would separate ranking from calibration (optional follow-up).
- **Exploratory (onset state):** most model warnings fire while fps is still within 20% of baseline. On Teams, abrupt
  onsets are warned as often as gradual ones. The traffic rule warns almost only declines already under way.

### Tier 1 supplementary analyses (added 2026-11-12, after the protocol; reported as supplementary or exploratory)

| Item | Script → output | Finding |
|---|---|---|
| Matched-FA curves (oracle thresholds on test; partial AUC of share ≥ 3 s up to 20 FA/h) | `36_matched_fa.py` → `results/matched/` | see below |
| Target recalibration of transferred models | `38_recalibration.py` → `results/transfer/recalibration.csv` | see below |
| H3 bounds and Holm correction | `37_multiplicity.py` → `results/main/multiplicity.csv` | see below |
| Onset predictability by impairment profile | `35_onset_predictability.py` → `results/main/onset_predictability*.csv` | see below |
| Event study around onsets | `39_event_study.py` → `results/main/event_study.{csv,png}` | see below |

**Matched-FA curves:**
- **H3** stays null: pAUC Meet +1.9 pts [−5.3, +11.0], Teams +1.0 [−2.1, +4.6].
- **H2** holds for Meet (+18.3 [9.5, 28.7]). It is still not established for Teams (+5.2 [−0.7, +11.6]).
- **Model vs telemetry:** the model beats both telemetry baselines on Teams (+8.3 [4.0, 12.8] vs `telemetry_rf`). It
  is **not** significant on Meet once FA is matched (+7.6 [−1.4, +15.9]), so the Meet claim depends on calibration.
- **Transfer:** a ranking loss on Meet (−11.3 [−22.3, −1.1]); on Teams it is small and not significant
  (−4.5 [−9.5, +0.2]).
- **Pooled:** no difference on either app. The earlier pooled gain (Teams) and loss (Meet) were calibration effects.

**Recalibration** (fa10 on the target's validation fold; share ≥ 3 s):
- With labelled target calls, the target budget is met (Meet 10.1, Teams 9.2 FA/h).
- Share warned recovers from 3.1% to 11.1% (Meet) and from 3.8% to 8.0% (Teams). The remaining loss vs in-app is
  −9.3 [−20.4, +0.4] and −4.4 [−9.2, +0.2].
- The label-free version (alarm rate on unlabelled target calls) under-shoots the budget (6–9 FA/h) and recovers
  less (Meet 7–10%, Teams 6–8%). With only 10 Meet calls it fails, because 10 calls are ~7 min of traffic.
- Conclusion: transfer failure is about half calibration, half ranking (more ranking on Meet).

**Bounds and Holm correction:**
- At the primary endpoint, RTP gains above +10.0 pts (Meet) and +2.3 pts (Teams) are excluded.
- H3 secondary: 6 of 24 significant uncorrected, 1 after Holm (Teams, fa20, h = 5: +7.9 [3.2, 12.7]). All
  significant H3 secondaries are Teams at fa20, h = 5 or valF1, and all are positive, so this is weak evidence that
  RTP helps Teams at looser budgets and longer horizons.
- H2 secondary: all 18 Meet budget-rule comparisons survive Holm; no Teams comparison does.

**Onset predictability:**
- Mostly null. The pooled regression has no term with a CI excluding OR = 1.
- Teams onsets in low-latency calls are warned more often (21–23% vs 6–9%), but Meet tends the other way, so this is
  exploratory only.
- Loss is non-zero for only 3 onsets and cannot be analysed.

**Event study:**
- **Teams:** fps is flat at baseline until t − 1, but bytes/s depart from t − 6 s and inter-arrival std from t − 3 s
  (sustained CI excluding 0). The network leads the video. Proposed key figure.
- **Meet:** fps declines from about t − 4 s, with packets, bytes, bursts and inter-arrival std departing from t − 2
  to t − 4 s.
- Post-onset spikes come from a few calls with very stable control periods.

### Step 6 analyses (done 2026-11-13, `40_small_analyses.py` → `v2/results/analysis/`)

- **Label–network disagreement (16 onsets).** Removing the 11 Teams onsets changes nothing material:
  - primary endpoint 12.4% → 12.6%;
  - H2 +5.6 → +6.4 pts [−0.0, 12.5];
  - H3 −1.4 → −2.0 [−5.7, 2.0];
  - model − telemetry +8.8 → +9.6 [4.8, 14.5].
  - In Webex the 5 flagged onsets account for most warned onsets: the random forest warns 32% of them vs 7.5% of
    the other 16, and telemetry 56% vs 12.5%. This suggests they are label events visible in the fps history
    (descriptive, 5 onsets).
- **Trade-off figure** (`tradeoff.png`): share ≥ 3 s against the FA/h reached, at budgets 5/10/20 and valF1.
  - Meet: both random forests lie above the telemetry, traffic and random curves at every budget.
  - Teams: the model leads at low budgets, and the curves converge at ~40–80 FA/h.
  - The random-alarm curve shows what high-budget operating points are worth: about 25–40% of onsets at
    ~200 FA/h.
- **Delivered warning** (`delivered_warning.png`): the share warned falls roughly linearly with the required
  warning. Meet IP/UDP: 28% warned at all, 16% ≥ 3 s, 11% ≥ 5 s, 1% ≥ 8 s. Teams IP/UDP: 17%, 12%, 8%, 3%.
- **Webex** (descriptive; 21 onsets in 14 calls): random forest 13% (IP/UDP) and 15% (RTP) at ~8–9 FA/h; telemetry
  22–23%; traffic rule and random 0%. H1 −4.2 ms (10 calls, 40% positive).

## 2. Remaining steps

### Step 4: Transfer Meet ↔ Teams (`v2/34_transfer.py`)

**Question.** Does a model trained on one application warn onsets in the other, and does pooling both help?

**Design.** This is the v1 transfer design, brought up to the current protocol.

- **Calls and labels:** RTP-eligible calls of Meet and Teams, received label, shift +1, IP/UDP features.
- **Folds:** built over the *union* of impairment profiles (a profile's calls of both apps share a fold), balanced on
  the target's onsets, with seed 2000 + r for draws r = 0–4.
  - No target test call shares a profile with any training or validation call. This is asserted per fold.
  - Naive "train on all of the other app" would leak profiles: every Teams profile is also a Meet profile.
- **Conditions per target app T** (S = the other app). All three use the same test calls:

  | Condition | Train | Validate (threshold) | Test |
  |---|---|---|---|
  | in-app | T | T | T |
  | transfer | S | S (no target labels used) | T |
  | pooled | S + T | S + T | T |

- **Model and task:** random forest (fixed hyperparameters), h = 1. Rules fa10 (primary) and valF1.
- **Metrics:**
  - share warned ≥ 3 s, recall, F1, and **the FA/h reached on the target**;
  - the budget is set on the source, so the reached rate can drift; that drift is itself a result.
- **Uncertainty:** paired differences transfer − in-app and pooled − in-app. Call-level bootstrap over the target's
  calls sorted by id, same resamples as everywhere. Five-draw mean, range and CI.
- **Check:** in-app numbers will differ slightly from the main grid, because the folds are built over the union.
  That is expected, and the main grid stays the headline.

**Reporting rule.** A transfer CI below 0 is reported as "does not transfer". A CI that includes 0 is reported as
"no detectable loss", not as equivalence.

### Step 5: Sensitivity (headline only)

**Question.** Do the headline numbers and the three hypothesis conclusions survive reasonable changes to the label
and to scoring?

**Design.**
- Run `05_cv_eval.py` with `--models random_forest --horizons 1 --call-set rtp_eligible`, five draws, both settings,
  all three apps. The random and traffic controls are computed by default.
- One run per variant:

  | Variant | Flag | Why |
  |---|---|---|
  | decoded label | `--label decoded` | frames decoded instead of received |
  | short window | `--wmax 5` | credit only onsets ≤ 6 s after the decision |
  | label shift 0 | `--label-shift 0` | alignment uncertainty (Meet: best lag +1 s for only 54% of calls) |
  | label shift +2 | `--label-shift 2` | same |

- Combine each variant with `29_combine_settings.py --dir results/sensitivity/<variant>`.
- **Report:** primary endpoint, H2 and H3 differences per variant, beside the main values.

**Reporting rule.** A conclusion that flips sign or loses its CI under a variant is reported as sensitive to that
choice. No variant replaces the primary analysis.

### Step 6: Remaining analyses (no new training)

1. **Label–network disagreement.** For the 16 onsets where the label and the network disagree
   (`v2/results/onsets_label_network_disagree.csv`):
   - report how often each method warns them, from `pre_onset_state_onsets.csv`;
   - plot their timelines;
   - re-compute the primary endpoint without them, to check they do not drive any result.
2. **Trade-off figure.** Share warned ≥ 3 s against the FA/h reached on test, at budgets 5/10/20 and valF1, for the
   random forest, traffic rule, random alarms and both telemetry baselines, per app and setting. Built from
   `settings_summary.csv`; no new runs.
3. **Delivered-warning distribution.** Pool the per-draw `leadcdf` outputs into one CDF per app and setting.
4. **Webex descriptive table.** Counts and point estimates only (14 calls with an onset).

### Step 7: Write-up

Final report / paper outline. Each result maps to one table or figure.

| Section | Content | Source |
|---|---|---|
| System model | observer, visibility levels, ground truth | protocol §2 |
| Data and labels | calls, onsets, alignment and its uncertainty | protocol §3–4, label checks |
| Task and scoring | onset, credited window, delivered warning, alarm policy | protocol §5 |
| Main result | Table: primary endpoint and secondary metrics × app × setting | `settings_summary.csv` |
| Hypotheses | H1 table, H2 and H3 paired differences | `h1_timing.csv`, `settings_pairwise.csv` |
| Trade-off | Figure: share warned vs FA/h | step 6.2 |
| What carries the signal | Ablation table (drop and permutation) | `ablation.csv` |
| Generalisation | Transfer table | step 4 |
| Robustness | Sensitivity table | step 5 |
| Error analysis | timelines, abrupt vs gradual (exploratory), disagreement onsets | steps 6.1, 31, 32 |
| Limitations | no impairment schedules, in-lab only, Webex small, Meet alignment, multiple secondary comparisons | — |

### Housekeeping

- **Changelog:** a `docs/CHANGELOG.md` entry for scripts 31–34, marking 32 (onset state) as exploratory and
  recording that 33 and 34 apply the protocol's runs 3 and 4.
- **Tests:**
  - a test that `33_ablation.family()` assigns every feature column;
  - the transfer leak assertion.
  - Run the whole suite before each commit of results.
- **README:** headline results and a pointer to this plan once steps 4–6 are done.
- **Needs the authors' decision:**
  - pushing the local commits and the `protocol-v2-frozen` tag to GitHub;
  - the LICENSE;
  - scrubbing the local username from logged paths.

## 3. Order and effort

| Order | Work | Compute | Depends on |
|---|---|---|---|
| 1 | Step 4: transfer (2 targets × 5 draws) | ~30 min | — |
| 2 | Step 6.1–6.4: analyses and figures | minutes | — |
| 3 | Step 5: sensitivity (4 variants × 3 apps × 2 settings × 5 draws) | ~2–3 h, background | — |
| 4 | Changelog, tests, README | — | 1–3 |
| 5 | Write-up | — | all |
