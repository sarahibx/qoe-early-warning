"""Round 7, paper: every number the paper reports, as LaTeX macros written from the result CSVs.

Writes ../paper/numbers.tex (one \\newcommand per number; a CI macro ends in "CI") and ../paper/numbers_check.csv
(macro, value, CI, source file and row, the value in the claims doc, and whether they agree). No number is typed into
the paper: the text and tables use these macros only.

Conventions: percentages and percentage points with one decimal; FA/h with one decimal; seconds as stated per macro;
negative signs as \\ensuremath{-}; CIs are 95% (profile-level bootstrap for vcaml, block bootstrap for the testbed)
unless the macro name says otherwise.

Usage (from v2/): python 79_paper_numbers.py
"""
import csv
import re
from pathlib import Path

import numpy as np
import pandas as pd

R = Path("results")
FN = R / "final"
OUT = Path("../paper")
MAC, CHECK = [], []


# ------------------------------------------------------------------------------------------------ formatting
def num(x, d=1, sign=False):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        raise ValueError("missing value")
    s = f"{x:+.{d}f}" if sign else f"{x:.{d}f}"
    if s in ("-0.0", "-0"):
        s = "+0.0" if sign else "0.0"
    return s.replace("-", r"\ensuremath{-}")


def ci(lo, hi, d=1):
    return f"[{num(lo, d)}, {num(hi, d)}]"


def intg(x):
    return f"{int(round(x)):,}".replace(",", "{,}")


def put(name, value, src, expect=None, cival=None, expect_ci=None):
    """value: formatted string; expect: claims-doc value (float or None); cival / expect_ci: CI pair."""
    assert re.fullmatch(r"[A-Za-z]+", name), name
    MAC.append((name, value))
    try:
        plain = float(re.sub(r"[^0-9.+-]", "", value.replace(r"\ensuremath{-}", "-").replace("{,}", "")))
    except ValueError:                       # an interval-only macro
        plain = value.replace(r"\ensuremath{-}", "-")
    ok = None if expect is None else abs(plain - expect) < 0.051
    row = dict(macro=name, value=plain, ci="", source=src, claims_doc="" if expect is None else expect,
               claims_doc_ci="", match="" if ok is None else ok)
    if cival is not None:
        MAC.append((name + "CI", ci(*cival[0], d=cival[1]) if isinstance(cival[0], tuple) else ci(*cival)))
        lo, hi = cival if not isinstance(cival[0], tuple) else cival[0]
        row["ci"] = f"[{lo:.1f}, {hi:.1f}]"
        if expect_ci is not None:
            row["claims_doc_ci"] = f"[{expect_ci[0]}, {expect_ci[1]}]"
            okc = abs(round(lo, 1) - expect_ci[0]) < 0.051 and abs(round(hi, 1) - expect_ci[1]) < 0.051
            row["match"] = bool((ok is None or ok) and okc)
    CHECK.append(row)


def share(name, r, col, src, expect=None, expect_ci=None, lo=None, hi=None):
    """A share (0-1) as a percentage with its CI columns col_lo / col_hi (or lo / hi)."""
    lo, hi = r[lo or f"{col}_lo"], r[hi or f"{col}_hi"]
    put(name, num(100 * r[col]), src, expect, (100 * lo, 100 * hi), expect_ci)


def diff(name, r, col, src, expect=None, expect_ci=None, lo=None, hi=None):
    lo, hi = r[lo or f"{col}_lo"], r[hi or f"{col}_hi"]
    put(name, num(100 * r[col], sign=True), src, expect, (100 * lo, 100 * hi), expect_ci)


def one(df, **kw):
    m = np.ones(len(df), bool)
    for k, v in kw.items():
        m &= (df[k] == v).to_numpy()
    assert m.sum() == 1, f"{kw}: {m.sum()} rows"
    return df[m].iloc[0]


APP = {"meet": "Meet", "teams": "Teams"}


# ------------------------------------------------------------------------------------------------ vcaml
def vcaml():
    T1 = pd.read_csv(FN / "t1_cluster_bootstrap.csv")
    T2 = pd.read_csv(FN / "t2_operating_curve.csv")
    SS = pd.read_csv(R / "main" / "settings_summary.csv")
    E = {"meet": dict(warn=(16.4, (8.8, 24.9)), rnd=(1.3, None), rule=(0.0, None), h2=(16.4, (8.8, 24.9)),
                      h3=(3.1, (-3.3, 10.0)), h1=(4.2, (1.4, 6.8)), transfer=3.1, inapp=20.4),
         "teams": dict(warn=(12.4, (8.0, 17.4)), rnd=(1.2, None), rule=(6.8, None), h2=(5.6, (-0.5, 11.9)),
                       h3=(-1.4, (-5.2, 2.5)), h1=(3.9, (0.2, 7.7)), transfer=3.8, inapp=12.4)}
    for app, A in APP.items():
        e = E[app]
        t = lambda q: one(T1, app=app, quantity=q)
        src = "t1_cluster_bootstrap.csv"
        put(f"warn{A}", num(100 * t("network model, IP/UDP").estimate), src, e["warn"][0],
            (100 * t("network model, IP/UDP").profile_lo, 100 * t("network model, IP/UDP").profile_hi), e["warn"][1])
        for key, q in (("RTP", "network model, RTP"), ("Rule", "traffic-change rule"), ("Random", "random alarms"),
                       ("FpsHistory", "receiver frame-rate history")):
            r = t(q)
            ex = {"Random": e["rnd"][0], "Rule": e["rule"][0]}.get(key)
            put(f"warn{A}{key}", num(100 * r.estimate), src, ex, (100 * r.profile_lo, 100 * r.profile_hi))
        for key, q, ex in (("MinusRandom", "model - random alarms", None), ("HTwo", "H2: model - traffic rule (IP/UDP)",
                                                                            e["h2"]),
                           ("HThree", "H3: RTP - IP/UDP", e["h3"])):
            r = t(q)
            put(f"{key[0].lower() + key[1:]}{A}", num(100 * r.estimate, sign=True), src, None if ex is None else ex[0],
                (100 * r.profile_lo, 100 * r.profile_hi), None if ex is None else ex[1])
        r = t("pre-onset - control iat_std (ms)")
        put(f"hOne{A}", num(r.estimate), src + " (ms)", e["h1"][0], (r.profile_lo, r.profile_hi), e["h1"][1])
        put(f"hOne{A}ThroughputCI", ci(r.throughput_lo, r.throughput_hi), src + " throughput-clustered")
        put(f"transfer{A}", num(100 * t("transfer (fa10)").estimate), src, e["transfer"],
            (100 * t("transfer (fa10)").profile_lo, 100 * t("transfer (fa10)").profile_hi))
        put(f"inappTransferFolds{A}", num(100 * t("in-app (fa10)").estimate), src, e["inapp"])
        # test FA/h and precision at the primary operating point (main grid)
        for key, setting, meth in (("", "ipudp", "random_forest"), ("RTP", "rtp", "random_forest"),
                                   ("Rule", "ipudp", "traffic_change"), ("Random", "ipudp", "random")):
            r = one(SS, app=app, setting=setting, rule="fa10", method=meth, h=1)
            put(f"fa{A}{key}", num(r.fa_per_hour), "main/settings_summary.csv fa10 h1")
            put(f"prec{A}{key}", num(100 * r.precision), "main/settings_summary.csv fa10 h1")
        r = one(SS, app=app, setting="ipudp", rule="fa10", method="random_forest", h=1)
        put(f"calls{A}", intg(r.calls), "main/settings_summary.csv (RTP-eligible calls)")
        put(f"onsets{A}", intg(r.events), "main/settings_summary.csv")
        put(f"callsWithOnset{A}", intg(r.calls_with_onset), "main/settings_summary.csv")
        for h, w in ((3, "Three"), (5, "Five")):
            r = one(T2, app=app, h=h, setting="ipudp", method="random_forest", budget=10)
            share(f"warn{A}H{w}", r, "share_ge3", f"t2_operating_curve.csv h{h} fa10")
    ratio = min(one(T1, app=a, quantity="network model, IP/UDP").estimate /
                one(T1, app=a, quantity="random alarms").estimate for a in APP)
    put("ratioRandomMin", num(ratio, 0), "t1_cluster_bootstrap.csv (model / random alarms, lower of the two apps)",
        10)
    w = one(SS, app="webex", setting="ipudp", rule="fa10", method="random_forest", h=1)
    put("onsetsWebex", intg(w.events), "main/settings_summary.csv (descriptive)", 21)
    put("callsWithOnsetWebex", intg(w.calls_with_onset), "main/settings_summary.csv", 14)
    put("callsWebex", intg(w.calls), "main/settings_summary.csv")
    put("warnWebex", num(100 * w.share_ge3), "main/settings_summary.csv (descriptive, no CI)")
    put("faWebex", num(w.fa_per_hour), "main/settings_summary.csv")

    # T3 shuffled labels, T7 model families
    T3 = pd.read_csv(FN / "t3_negative_controls.csv")
    T7 = pd.read_csv(FN / "t7_model_families.csv")
    for app, A in APP.items():
        share(f"shuffled{A}", one(T3, app=app, condition="(a) shuffled labels"), "share_ge3", "t3_negative_controls.csv")
        for m, M in (("logreg", "LogReg"), ("hgb", "Hgb")):
            r = one(T7, app=app, setting="ipudp", model=m)
            share(f"warn{A}{M}", r, "share_ge3", "t7_model_families.csv")
            diff(f"minusRandom{A}{M}", r, "minus_random", "t7_model_families.csv")
    diff("hThreeMeetHgb", one(T7, app="meet", setting="rtp", model="hgb"), "H3_rtp_minus_ipudp",
         "t7_model_families.csv (rtp - ipudp, hgb)", 7.1, (0.5, 14.1))

    # R1 low budgets, W1 per-fold rates
    R1 = pd.read_csv(FN / "r1_operating_curve.csv")
    for app, A, b, w, ex, exci, exfa in (("meet", "Meet", 2, "Two", 4.4, (1.1, 8.4), 1.5),
                                         ("teams", "Teams", 1, "One", 2.9, (1.3, 4.6), 1.1),
                                         ("teams", "Teams", 2, "Two", 6.4, (3.8, 9.4), 2.4),
                                         ("meet", "Meet", 20, "Twenty", 24.0, None, None),
                                         ("teams", "Teams", 20, "Twenty", None, None, None),
                                         ("meet", "Meet", 5, "Five", None, None, None),
                                         ("teams", "Teams", 5, "Five", None, None, None)):
        r = one(R1, app=app, h=1, setting="ipudp", method="random_forest", budget=b)
        share(f"low{A}Budget{w}", r, "share_ge3", f"r1_operating_curve.csv budget {b}", ex, exci)
        put(f"low{A}Budget{w}FA", num(r.fa_per_hour), f"r1_operating_curve.csv budget {b}", exfa)
        rr = one(R1, app=app, h=1, setting="ipudp", method="random", budget=b)
        put(f"low{A}Budget{w}Random", num(100 * rr.share_ge3), f"r1_operating_curve.csv budget {b} random")
    W1 = pd.read_csv(FN / "w1_guaranteed.csv")
    for app, A, ex in (("meet", "Meet", 28), ("teams", "Teams", 36)):
        r = one(W1, setting="in-app", app=app, budget=10, version="current (R1 rule)")
        put(f"foldsOverBudget{A}", num(100 * (1 - r.share_folds_within_pooled), 0), "w1_guaranteed.csv", ex)
        put(f"foldMaxFA{A}", num(r.fold_pooled_max, 0), "w1_guaranteed.csv")
    r = one(W1, setting="transfer", app="meet", budget=10, version="guaranteed, label-free")
    share("crcTransferMeet", r, "share_ge3", "w1_guaranteed.csv (transfer, CRC, fa10)", 19.1)
    put("crcTransferMeetFA", num(r.fa_per_hour), "w1_guaranteed.csv")

    # T4 decline start
    T4 = pd.read_csv(FN / "t4_decline_start.csv")
    TD = pd.read_csv(FN / "t4_decline_summary.csv")
    for app, A, ex, exci in (("meet", "Meet", 11.1, (5.0, 18.2)), ("teams", "Teams", 11.5, (7.3, 16.3))):
        share(f"decline{A}", one(T4, app=app, setting="ipudp", method="random_forest"), "decline_ge3",
              "t4_decline_start.csv", ex, exci)
        d = one(TD, app=app)
        put(f"abrupt{A}", num(100 * (1 - d.D_ge1), 0), "t4_decline_summary.csv (1 - share D >= 1)",
            64 if app == "teams" else None)
        put(f"declineMedian{A}", num(d.D_median, 0), "t4_decline_summary.csv (s)", 1 if app == "meet" else None)

    # T5 per-onset precedence, event study
    T5 = pd.read_csv(FN / "t5_precedence.csv")
    for app, A in APP.items():
        for st, S in (("lead_bytes", "Bytes"), ("lead_iat_std", "Iat")):
            diff(f"precedence{A}{S}", one(T5, app=app, statistic=st), "diff", "t5_precedence.csv (traffic - fps first)")
    ES = pd.read_csv(FN / "event_study_b2000" / "event_study.csv").groupby(["app", "feature"]) \
        .earliest_sustained_departure.first()
    put("eventTeamsBytes", num(-ES["teams", "bytes"], 0), "event_study.csv (s before onset)", 6)
    put("eventTeamsIat", num(-ES["teams", "iat_std"], 0), "event_study.csv (s before onset)", 3)
    m = -ES["meet"].dropna()
    m = m[[k for k in ("bytes", "pkts", "iat_std", "bursts") if k in m]]
    put("eventMeetFrom", num(m.min(), 0), "event_study.csv (Meet, earliest of bytes/pkts/iat/bursts)", 2)
    put("eventMeetTo", num(m.max(), 0), "event_study.csv", 4)

    # T6 temporal baselines, R4 history
    T6 = pd.read_csv(FN / "t6_temporal_baselines.csv")
    R4 = pd.read_csv(FN / "r4_history_length.csv")
    for app, A, exg, exd in (("meet", "Meet", 8.0, -8.4), ("teams", "Teams", 3.6, -8.8)):
        r = one(T6, app=app, rule="fa10", method="gru")
        share(f"gru{A}", r, "share_ge3", "t6_temporal_baselines.csv", exg)
        put(f"gruMinus{A}", num(100 * r.share_ge3_minus_random_forest, sign=True), "t6_temporal_baselines.csv", exd)
        share(f"cusum{A}", one(T6, app=app, rule="fa10", method="cusum"), "share_ge3", "t6_temporal_baselines.csv")
        for hs, w in ((5, "Five"), (20, "Twenty")):
            r = one(R4, app=app, history_s=hs)
            share(f"history{w}{A}", r, "share_ge3", "r4_history_length.csv")
            diff(f"history{w}Minus{A}", r, "share_ge3_minus_11", "r4_history_length.csv")

    # Ablation (progress report 3)
    AB = pd.read_csv(R / "ablation" / "ablation.csv")
    ab = AB[(AB.setting == "ipudp") & (AB.rule == "fa10")]
    put("ablationMaxLoss", num(100 * ab[ab.variant.str.startswith("drop:")].share_ge3_loss.max()),
        "ablation/ablation.csv (max loss when one family is removed)", 3.1)
    for app, A in APP.items():
        for v, V in (("perm:rate", "Rate"), ("perm:inter-arrival", "Iat")):
            put(f"perm{V}{A}", num(100 * one(ab, app=app, variant=v).share_ge3), "ablation/ablation.csv")

    # T8 error analysis, R7 baseline floor
    G = pd.read_csv(FN / "t8_onset_groups.csv")
    put("bytesWarnedMeet", num(100 * one(G, app="meet", group="warned").bytes_change_mean, 0),
        "t8_onset_groups.csv (mean %)", -31)
    put("bytesMissedMeet", num(100 * one(G, app="meet", group="missed").bytes_change_mean, 0),
        "t8_onset_groups.csv (mean %)", -20)
    put("durWarnedTeams", num(one(G, app="teams", group="warned").duration_s_mean), "t8_onset_groups.csv (s)", 4.9)
    put("durMissedTeams", num(one(G, app="teams", group="missed").duration_s_mean), "t8_onset_groups.csv (s)", 9.0)
    for app, A, ex in (("meet", "Meet", 72.4), ("teams", "Teams", 83.3)):
        put(f"missed{A}", num(100 * one(G, app=app, group="missed").share), "t8_onset_groups.csv", ex)
        put(f"late{A}", num(100 * one(G, app=app, group="late").share), "t8_onset_groups.csv")
    FA = pd.read_csv(FN / "t8_false_alarm_summary.csv")
    for app, A, ex in (("meet", "Meet", 18), ("teams", "Teams", 14)):
        put(f"faByteDrop{A}", num(-100 * one(FA, app=app, kind="change", context="bytes_change").fa_mean, 0),
            "t8_false_alarm_summary.csv (byte rate below recent median at a false alarm, mean %)", ex)
    R7 = pd.read_csv(FN / "r7_baseline_floor.csv")
    for app, A, ex in (("meet", "Meet", 1.0), ("teams", "Teams", 1.7)):
        r = one(R7, app=app, setting="ipudp", method="random_forest", definition="floor 5 fps")
        put(f"floorCut{A}", num(-r.fa_per_hour_minus_original), "r7_baseline_floor.csv (FA/h removed)", ex,
            (-r.fa_per_hour_minus_original_hi, -r.fa_per_hour_minus_original_lo),
            (0.7, 2.9) if app == "teams" else None)

    # T10 + R3 transfer and label-free calibration
    R3 = pd.read_csv(FN / "r3_labelfree.csv")
    T10 = pd.read_csv(FN / "t10_transfer_labels.csv")
    TR = pd.read_csv(FN / "t10_transfer_reference.csv")
    for app, A, ex, exci, exfa, exd, exi, exici, ex10 in (
            ("meet", "Meet", 11.6, (5.5, 18.3), 11.7, 8.4, -8.9, (-20.0, 1.5), 7.6),
            ("teams", "Teams", 8.0, (5.0, 11.6), 8.2, 4.2, -4.4, (-9.1, 0.3), 7.0)):
        r = one(R3, target=app, condition="label-free (matched rate), all unlabelled")
        share(f"labelFree{A}", r, "share_ge3", "r3_labelfree.csv", ex, exci)
        put(f"labelFree{A}FA", num(r.fa_per_hour), "r3_labelfree.csv", exfa)
        diff(f"labelFreeMinusTransfer{A}", r, "share_ge3_minus_transfer", "r3_labelfree.csv", exd)
        diff(f"labelFreeMinusInapp{A}", r, "share_ge3_minus_in-app", "r3_labelfree.csv", exi, exici)
        r = one(R3, target=app, condition="label-free (10/h), all unlabelled")
        share(f"labelFreeTen{A}", r, "share_ge3", "r3_labelfree.csv (fixed 10 alarms/h)", ex10)
        put(f"labelFreeTen{A}FA", num(r.fa_per_hour), "r3_labelfree.csv")
        put(f"transferFA{A}", num(one(TR, target=app, condition="transfer").fa_per_hour),
            "t10_transfer_reference.csv")
        rc = T10[(T10.target == app) & (T10["mode"] == "recalibrate") & (T10.fa_per_hour <= 10)].k_lab.min()
        put(f"recalCalls{A}", intg(rc), "t10_transfer_labels.csv (fewest labelled calls within 10 FA/h)",
            40 if app == "meet" else 20)

    # R2 observation limit (MMSys 2024 emulated)
    S = pd.read_csv(FN / "r2_mmsys" / "r2_mmsys_summary.csv")
    for meas, M, ex, exci in (("delay_rise", "Delay", 0.18, (0.12, 0.18)), ("rate_fall", "Rate", 0.12, (0.12, 0.21)),
                              ("quality_drop", "Quality", 1.38, (1.14, 1.80))):
        r = one(S, kind="drop", measure=meas)
        put(f"capDrop{M}", num(r.median_s, 2), "r2_mmsys_summary.csv (median s)", ex,
            ((r.median_lo, r.median_hi), 2), exci)
        put(f"placebo{M}WithinOne", num(100 * one(S, kind="placebo", measure=meas).share_within_1s, 0),
            "r2_mmsys_summary.csv (placebo, % within 1 s)")
    r = one(S, kind="drop", measure="delay_rise")
    put("capDrops", intg(r.events), "r2_mmsys_summary.csv", 128)
    put("capDropCalls", intg(r.calls), "r2_mmsys_summary.csv", 26)
    D = pd.read_csv(FN / "r2_mmsys" / "r2_mmsys_drops.csv")
    d = D[(D.kind == "drop") & (~D.delay_rise_censored.astype(bool)) & (D.quality_drop_censored.astype(str) == "False")]
    lead = d.quality_drop - d.delay_rise
    put("capDropLeadMedian", num(lead.median(), 2), "r2_mmsys_drops.csv (quality minus delay, s; descriptive)", 1.08)
    put("capDropLeadThree", num(100 * (lead >= 3).mean(), 0), "r2_mmsys_drops.csv (% of drops; descriptive)", 14)
    put("capDropBoth", intg(len(d)), "r2_mmsys_drops.csv", 108)
    put("capSample", intg(len(pd.read_csv(FN / "r2_mmsys" / "r2_mmsys_sample.csv"))), "r2_mmsys_sample.csv", 600)

    # S1 receiver statistics, S2 adaptation, S3 out-of-bag thresholds
    S1 = pd.read_csv(FN / "s1_receiver_stats.csv")
    for app, A, ex, exci in (("meet", "Meet", 22.2, (12.5, 33.2)), ("teams", "Teams", 10.2, (6.1, 14.5))):
        r = one(S1, app=app, model="A: receiver statistics")
        share(f"receiver{A}", r, "share_ge3", "s1_receiver_stats.csv", ex, exci)
        diff(f"receiverMinus{A}", r, "share_ge3_minus_ipudp", "s1_receiver_stats.csv")
        diff(f"receiverPlusIPUDPMinus{A}", one(S1, app=app, model="B: statistics + IP/UDP"), "share_ge3_minus_ipudp",
             "s1_receiver_stats.csv", 8.9 if app == "meet" else None, (2.0, 15.8) if app == "meet" else None)
    S2 = pd.read_csv(FN / "s2_adaptation_tests.csv")
    put("heightHeldMeet", num(100 * one(S2, subset="all onsets", test="(c) frame height held through 0..+2").meet_share,
                              0), "s2_adaptation_tests.csv", 98)
    put("heightLoweredTeams", num(100 * one(S2, subset="all onsets", test="(a) frame height lowered in -5..-1")
                                  .teams_share, 0), "s2_adaptation_tests.csv", 32)
    S3 = pd.read_csv(FN / "s3_labelfree_inapp.csv")
    for app, A, ex, exci in (("meet", "Meet", 3.6, (-0.4, 7.4)), ("teams", "Teams", 0.5, (-0.7, 1.7))):
        r = one(S3, app=app, condition="out-of-bag training threshold")
        diff(f"oob{A}", r, "share_ge3_minus_labelled", "s3_labelfree_inapp.csv", ex, exci)
        put(f"oobFAChange{A}", num(r.fa_per_hour_minus_labelled, sign=True), "s3_labelfree_inapp.csv")

    # U1 visibility, U2 equivalence, U3 operator view, U4 shift, U5 cost, U6b real-world alarms
    U1 = pd.read_csv(FN / "u1_visibility.csv")
    for app, A, exf, exd, exdci, exs10, exs100 in (("meet", "Meet", 16.4, 0.0, (-4.7, 4.8), 4.9, 0.0),
                                                   ("teams", "Teams", 11.1, -1.4, (-4.9, 2.0), 7.3, 2.3)):
        r = one(U1, app=app, view="flow")
        share(f"counters{A}", r, "share_ge3", "u1_visibility.csv", exf)
        diff(f"countersMinus{A}", r, "share_ge3_minus_full", "u1_visibility.csv", exd, exdci)
        share(f"sampleTen{A}", one(U1, app=app, view="sample10"), "share_ge3", "u1_visibility.csv", exs10)
        share(f"sampleHundred{A}", one(U1, app=app, view="sample100"), "share_ge3", "u1_visibility.csv", exs100)
    put("countersFeatures", intg(one(U1, app="meet", view="flow").features), "u1_visibility.csv", 14)
    U2 = pd.read_csv(FN / "u2_rtp_equivalence.csv")
    for app, A, exci in (("meet", "Meet", (-2.6, 8.8)), ("teams", "Teams", (-4.5, 1.9))):
        r = one(U2, app=app)
        put(f"equiv{A}", num(100 * r.h3, sign=True), "u2_rtp_equivalence.csv", None,
            (100 * r.ci90_lo, 100 * r.ci90_hi), exci)
        put(f"equiv{A}P", num(r.tost_p, 2), "u2_rtp_equivalence.csv (TOST p)", 0.03 if app == "teams" else None)
    put("equivMargin", num(100 * U2.margin.iloc[0], 0), "u2_rtp_equivalence.csv (pp)", 5)
    U3 = pd.read_csv(FN / "u3_operator_view.csv")
    for app, A, exp, exd in (("meet", "Meet", 38, 20), ("teams", "Teams", 46, 7)):
        g = lambda q: one(U3, app=app, method="random_forest", quantity=q)
        put(f"precision{A}", num(100 * g("precision").estimate, 0), "u3_operator_view.csv", exp)
        put(f"degradedCovered{A}", num(100 * g("degraded seconds in episodes warned >= 3 s").estimate, 0),
            "u3_operator_view.csv", exd)
    g = lambda q: one(U3, app="teams", method="random_forest", quantity=q)
    put("longestThirdTeams", num(100 * g("share >= 3 s: longest third").estimate), "u3_operator_view.csv", 4.1)
    put("otherThirdsTeams", num(100 * g("share >= 3 s: other two thirds (length)").estimate), "u3_operator_view.csv",
        16.6)
    U4 = pd.read_csv(FN / "u4_shift.csv")
    r = one(U4, app="teams", condition="held-out tertile (low)")
    put("lowTertileTeams", num(100 * r.share_ge3), "u4_shift.csv", 2.2)
    put("lowTertileTeamsRef", num(100 * r.share_ge3_reference), "u4_shift.csv", 15.5)
    diff("highTertileMinusTeams", one(U4, app="teams", condition="held-out tertile (high)"),
         "share_ge3_minus_reference", "u4_shift.csv", -8.0)
    put("lowTertileOnsetsMeet", intg(one(U4, app="meet", condition="held-out tertile (low)").onsets), "u4_shift.csv", 7)
    U5 = pd.read_csv(FN / "u5_processing_cost.csv")
    r = one(U5, app="all")
    put("costBatchedMs", num(r.batched_ms_per_call_second, 2), "u5_processing_cost.csv", 0.45)
    put("costBatchedCalls", intg(round(r.batched_calls_per_core, -2)), "u5_processing_cost.csv (rounded to 100)", 2200)
    put("costStreamMs", num(r.streaming_ms_median, 0), "u5_processing_cost.csv", 30)
    put("costStreamCalls", num(r.streaming_calls_per_core_median, 0), "u5_processing_cost.csv", 33)
    U6 = pd.read_csv(FN / "u6b_realworld_alarms.csv")
    for app, A, exa, exc, exh, exl in (("meet", "Meet", 0.0, 540, 1.1, 16.5), ("teams", "Teams", 0.1, 399, 1.4, 14.9)):
        r = one(U6, app=app)
        put(f"realAlarms{A}", num(r.realworld_alarms_per_hour), "u6b_realworld_alarms.csv", exa,
            (r.realworld_lo, r.realworld_hi), (0.0, 0.4) if app == "teams" else None)
        put(f"realCaptures{A}", intg(r.captures), "u6b_realworld_alarms.csv", exc)
        put(f"realHours{A}", num(r.monitored_hours), "u6b_realworld_alarms.csv", exh)
        put(f"labAlarms{A}", num(r.inlab_full_alarms_per_hour), "u6b_realworld_alarms.csv", exl)


# ------------------------------------------------------------------------------------------------ testbed (X1)
def testbed():
    X = pd.read_csv(FN / "x1_testbed" / "x1_step2.csv")
    p = X[(X.condition == "primary") & (X.rule == "fa10") & X.group.str.startswith("all")]
    g = lambda **kw: one(p, **kw)
    src = "x1_testbed/x1_step2.csv"
    r = g(setting="ipudp", method="random forest", h=1)
    share("tbWarn", r, "share_ge3", src, 15.8, (11.8, 19.8))
    put("tbWarnCallCI", ci(100 * r.share_ge3_call_lo, 100 * r.share_ge3_call_hi), src + " call-level")
    put("tbFA", num(r.fa_per_hour), src, 9.6, (r.fa_per_hour_lo, r.fa_per_hour_hi))
    put("tbRecall", num(100 * r.recall), src)
    put("tbPrec", num(100 * r.precision), src)
    diff("tbMinusRandom", r, "share_ge3_minus_random", src, 14.1, (10.2, 18.1))
    diff("tbMinusByte", r, "share_ge3_minus_byte", src, 10.2, (6.0, 14.4))
    rr = g(setting="rtp", method="random forest", h=1)
    share("tbWarnRTP", rr, "share_ge3", src)
    put("tbFARTP", num(rr.fa_per_hour), src)
    diff("tbRTPMinusIPUDP", rr, "share_ge3_minus_ipudp", src, 0.1, (-0.7, 0.8))
    for m, M in (("random alarms", "Random"), ("byte-rate rule", "Rule")):
        r2 = g(setting="ipudp", method=m, h=1)
        share(f"tbWarn{M}", r2, "share_ge3", src, 1.7 if M == "Random" else 5.6)
        put(f"tbFA{M}", num(r2.fa_per_hour), src)
    for h, w in ((3, "Three"), (5, "Five")):
        share(f"tbWarnH{w}", g(setting="ipudp", method="random forest", h=h), "share_ge3", src)
    # per policy (IP/UDP, h = 1, fa10)
    pol = X[(X.condition == "primary") & (X.rule == "fa10") & (X.setting == "ipudp") & (X.method == "random forest")
            & (X.h == 1) & X.group.str.startswith("policy")]
    vals = []
    for _, q in pol.iterrows():
        P = q.group.split()[1].upper().replace("V", "Pol")
        letter = "ABCDEF"[int(q.group.split()[1][1])]
        share(f"tbWarnPolicy{letter}", q, "share_ge3", src + f" {q.group}")
        diff(f"tbMinusRandomPolicy{letter}", q, "share_ge3_minus_random", src + f" {q.group}")
        put(f"tbOnsetsPolicy{letter}", intg(q.onsets), src)
        vals.append(100 * q.share_ge3)
    put("tbPolicyMin", num(min(vals)), src + " (lowest policy)", 9.6)
    put("tbPolicyMax", num(max(vals)), src + " (highest policy)", 24.9)
    # controls and sensitivities (IP/UDP, h = 1, fa10)
    s = lambda c: one(X, condition=c, rule="fa10", setting="ipudp", h=1,
                      method="shuffled-label forest" if c == "shuffle" else "random forest",
                      group="all policies (primary)")
    share("tbShuffled", s("shuffle"), "share_ge3", src, 2.5)
    diff("tbShuffledMinusRandom", s("shuffle"), "share_ge3_minus_random", src, 0.9)
    base = 100 * r.share_ge3
    shifts = []
    for c, C in (("shift-1", "ShiftMinus"), ("shift+1", "ShiftPlus")):
        share(f"tb{C}", s(c), "share_ge3", src)
        shifts.append(abs(100 * s(c).share_ge3 - base))
    put("tbShiftMaxChange", num(max(shifts)), src + " (largest |shift - primary|, pp)", 1.2)
    share("tbDropOne", s("drop1.0"), "share_ge3", src, 24.4)
    put("tbDropOneOnsets", intg(s("drop1.0").onsets), src, 289)
    dc = one(pd.read_csv(FN / "x1_testbed" / "x1_step2_decline.csv"), setting="ipudp", method="random forest")
    share("tbDecline", dc, "decline_ge3", "x1_testbed/x1_step2_decline.csv", 15.3, (11.4, 19.2))
    lag = pd.read_csv(FN / "x1_testbed" / "x1_step2_lag.csv")
    put("tbLag", num(lag.primary_shift_S.iloc[0], 0), "x1_testbed/x1_step2_lag.csv (s)", 0)
    put("tbLagCorr", num(one(lag, lag_s=0)["corr"], 2), "x1_testbed/x1_step2_lag.csv", 0.39)
    LC = pd.read_csv(FN / "x1_testbed" / "x1_step2_lag_calls.csv")
    put("tbLagCallsAtZero", intg((LC.best_lag == 0).sum()), "x1_testbed/x1_step2_lag_calls.csv", 1434)
    SM = pd.read_csv(FN / "x1_testbed" / "x1_summary.csv")
    a = one(SM, group="all policies (primary)")
    put("tbCalls", intg(a.calls), "x1_testbed/x1_summary.csv", 1500)
    put("tbOnsets", intg(a["onsets_0.5"]), "x1_testbed/x1_summary.csv", 981)
    put("tbCallsWithOnset", intg(a["calls_with_onset_0.5"]), "x1_testbed/x1_summary.csv", 585)
    put("tbAbrupt", num(100 * a["share_abrupt_0.5"], 0), "x1_testbed/x1_summary.csv", 58)
    put("tbLength", num(a.seconds_median, 0), "x1_testbed/x1_summary.csv (median s)", 218)
    put("tbPolicies", intg(SM.group.str.startswith("policy").sum()), "x1_testbed/x1_summary.csv", 6)


# ------------------------------------------------------------------------------------------------ Round 8 (post hoc)
DS = {"meet, lab": "Meet", "teams, lab": "Teams", "teams, testbed": "Tb"}
BW = {2: "Two", 5: "Five", 10: "Ten"}
ME = {"rf_ipudp": "Model", "rf_rtp": "RTP", "rule": "Rule", "random": "Random", "age": "Age"}


def review():
    """Y1-Y3 (post hoc, prompted by a review of the draft), the label-alignment sensitivity of the RTP comparison, the
    degenerate interval of the Meet byte-rate rule, the conformal threshold's bound and the cost-benefit break-even."""
    src = "y1_matched_rate.csv (post hoc, oracle thresholds)"
    bs = sorted(pd.read_csv(FN / "y1_matched_rate.csv").b.unique())
    put("matchedLow", num(bs[0], 0), src + " (lowest rate compared, FA/h)", 2)
    put("matchedMid", num(bs[1], 0), src + " (middle rate compared, FA/h)", 5)
    for _, r in pd.read_csv(FN / "y1_matched_rate.csv").iterrows():
        share(f"mr{DS[r.dataset]}{ME[r.method]}{BW[r.b]}", r, "share_at", src)
    CMP = {"rf_ipudp - random": "MinusRandom", "rf_ipudp - rule": "MinusRule", "rf_ipudp - age": "MinusAge",
           "rf_rtp - rf_ipudp": "RTPMinus"}
    for _, r in pd.read_csv(FN / "y1_matched_rate_diffs.csv").iterrows():
        diff(f"mr{DS[r.dataset]}{CMP[r.comparison]}{BW[r.b]}", r, "diff", "y1_matched_rate_diffs.csv (post hoc)")
    Y2 = pd.read_csv(FN / "y2_alarm_accounting.csv")
    src = "y2_alarm_accounting.csv (post hoc; fa10, h = 1)"
    for _, r in Y2[Y2.method.isin(["rf_ipudp", "random", "rule"])].iterrows():
        for col, q, kind in (("alarms_per_h", "Alarms", "rate"), ("unmatched_per_h", "Unmatched", "rate"),
                             ("degraded_alarms_per_h", "Degraded", "rate"), ("fa_per_h", "FA", "rate"),
                             ("precision_reported", "PrecRep", "share"), ("precision_any_credit", "PrecAny", "share"),
                             ("precision_ge3", "PrecThree", "share"), ("fa_share_last11", "EndFA", "share"),
                             ("time_share_last11", "EndTime", "share"), ("fa_per_h_without_last11", "FANoEnd", "rate")):
            name = f"acc{DS[r.dataset]}{ME[r.method]}{q}"
            if kind == "rate":
                put(name, num(r[col]), src, None, (r[f"{col}_lo"], r[f"{col}_hi"]))
            else:
                share(name, r, col, src)
    Y3 = pd.read_csv(FN / "y3_call_age.csv")
    src = "y3_call_age.csv (post hoc)"
    for ds, D in DS.items():
        g = lambda m: one(Y3, dataset=ds, method=m)
        r = g("age")
        share(f"age{D}", r, "share_ge3", src)
        put(f"age{D}FA", num(r.fa_per_hour), src, None, (r.fa_per_hour_lo, r.fa_per_hour_hi))
        diff(f"ageMinus{D}", g("rf_ipudp - age"), "share_ge3", src)
        share(f"ageThin{D}", g("age thinned to 10 FA/h"), "share_ge3", src + " (added after the Y3 result)")
        diff(f"ageThinMinus{D}", g("rf_ipudp - age thinned to 10 FA/h"), "share_ge3", src)
    AB = pd.read_csv(FN / "y3_call_age_budget.csv")
    assert (AB.budget_met_on_validation == 0).all(), "the text says no lab call-age validation threshold met the budget"
    put("ageFoldDraws", intg(AB.fold_draws.iloc[0]), "y3_call_age_budget.csv (lab fold-draws per app; none met 10 FA/h)")
    # label alignment +2 s (sensitivity runs of protocol v2; call-level bootstrap, B = 1000)
    SV = pd.read_csv(R / "sensitivity" / "sensitivity_verdicts.csv")
    r = one(SV, app="teams", conclusion="H3", metric="share_ge3", variant="shift2")
    put("shiftTwoHThreeTeams", num(100 * r.value, sign=True), "sensitivity/sensitivity_verdicts.csv (shift +2)", 6.6,
        (100 * r.lo, 100 * r.hi), (2.0, 10.7))
    MU = pd.read_csv(R / "main" / "multiplicity.csv")
    r = one(MU, family="H3", app="teams", rule="fa20", h=5)
    assert bool(r.significant_holm)
    put("holmTeamsRTP", num(100 * r.estimate, sign=True), "main/multiplicity.csv (H3 Teams, fa20, h = 5; Holm)", 7.9,
        (100 * r.lo, 100 * r.hi))
    SU = pd.read_csv(R / "sensitivity" / "sensitivity_summary.csv")
    for st, S, ex in (("ipudp", "IPUDP", 11.1), ("rtp", "RTP", 17.7)):
        put(f"shiftTwo{S}Teams", num(100 * one(SU, variant="shift2", app="teams", setting=st,
                                                  method="random_forest").share_ge3),
            "sensitivity/sensitivity_summary.csv (shift +2)", ex)
    # zero successes: exact (Clopper-Pearson) two-sided 95% upper bound for 0 of n onsets
    n = int(one(pd.read_csv(R / "main" / "settings_summary.csv"), app="meet", setting="ipudp", rule="fa10",
                method="random_forest", h=1).events)
    put("ruleMeetExactHi", num(100 * (1 - 0.025 ** (1 / n))), f"exact binomial upper bound, 0 of {n} onsets")
    # conformal threshold (W1): what is bounded
    W1 = pd.read_csv(FN / "w1_guaranteed.csv")
    r = one(W1, setting="transfer", app="meet", budget=10, version="guaranteed, label-free")
    put("crcTransferMeetPerCall", num(r.percall_fa_per_hour), "w1_guaranteed.csv (per-call mean FA/h, capped)", 7.2,
        (r.percall_fa_per_hour_lo, r.percall_fa_per_hour_hi))
    put("crcTransferMeetFoldsWithin", num(100 * r.share_folds_within_percall, 0),
        "w1_guaranteed.csv (fold-draws with per-call mean <= budget, %)")
    # cost-benefit (W5): net = q f E - c A per hour; break-even cost c* = q f E / A
    CB = pd.read_csv(FN / "w5_costbenefit_inputs.csv")
    for app, A in APP.items():
        r = one(CB, app=app, budget=10)
        put(f"cbAlarms{A}", num(r.alarms_per_hour), "w5_costbenefit_inputs.csv (fa10, alarms per monitored hour)")
        put(f"cbEpisode{A}", num(r.warned3_episode_s_per_hour), "w5_costbenefit_inputs.csv (s per hour)")
        for (q, f), w in (((0.2, 0.25), "Low"), ((0.5, 0.5), "Mid"), ((0.8, 1.0), "High")):
            put(f"cbBreak{w}{A}", num(q * f * r.warned3_episode_s_per_hour / r.alarms_per_hour, 2),
                f"w5_costbenefit_inputs.csv (q = {q}, f = {f}; degraded s per alarm)")


def review2():
    """Round 9 (post hoc, prompted by further reviews): lab sensitivity table, operator scale, onset ages, Z1-Z4."""
    SV = pd.read_csv(R / "sensitivity" / "sensitivity_verdicts.csv")
    put("wmaxShort", "5", "sensitivity variant wmax5 (alarm claims an onset within 5 s)")
    for app, A in APP.items():
        for var, V in (("shift0", "ShiftZero"), ("shift2", "ShiftTwo"), ("decoded", "Decoded"), ("wmax5", "Wmax")):
            r = one(SV, app=app, conclusion="primary (model level)", setting="ipudp", metric="share_ge3", variant=var)
            assert r.verdict == "holds", (app, var)
            share(f"sens{A}{V}", r, "value", "sensitivity/sensitivity_verdicts.csv (call-level bootstrap, B = 1000)",
                  lo="lo", hi="hi")
    # operator scale: alarms per hour for 1,000 concurrent calls at the primary point (Y2 rates per monitored hour)
    n = 1000
    put("scaleCalls", intg(n), "illustrative number of concurrent calls")
    put("scaleFalse", intg(n * 10), "budget (10 FA/h) x concurrent calls")
    Y2 = pd.read_csv(FN / "y2_alarm_accounting.csv")
    for app, A in APP.items():
        r = one(Y2, dataset=f"{app}, lab", method="rf_ipudp")
        put(f"scaleAll{A}", intg(round(n * r.alarms_per_h, -2)), "y2_alarm_accounting.csv alarms per monitored hour x "
            "concurrent calls (rounded to hundreds)")
    AG = pd.read_csv(FN / "z_onset_ages.csv")
    r = one(AG, dataset="meet, lab")
    put("onsetFirstMeet", intg(r.first_s), "z_onset_ages.csv (earliest Meet onset second)", 15)
    put("onsetLastMeet", intg(r.last_s), "z_onset_ages.csv (latest Meet onset second)", 34)
    review2_z()


def review2_z():
    """Z1-Z4 of Round 9 (post hoc)."""
    AU = pd.read_csv(FN / "z1_fallback_audit.csv")
    src = "z1_fallback_audit.csv (fold-draws where no validation candidate met the budget)"
    for ds, D in DS.items():
        r = one(AU, dataset=ds, method="age", budget="fa10")
        put(f"fb{D}Age", intg(r.fell_back), src)
        put(f"fb{D}AgeOf", intg(r.fold_draws), src)
    for app, A in APP.items():
        for m, M in (("cusum", "Cusum"), ("gru", "Gru")):
            r = one(AU, dataset=f"{app}, lab", analysis="T6 refit", method=m)
            assert r.refit_parts_differing == 0
            put(f"fb{A}{M}", intg(r.fell_back), src)
        und = AU[(AU.dataset == f"{app}, lab") & AU.analysis.str.startswith("main grid") & (AU.budget == "fa10")]
        put(f"und{A}MainGrid", intg(und.undetermined.sum()), src + " (main grid, fa10 = fa5 alarms: undetermined)")
        put(f"und{A}MainGridOf", intg(und.fold_draws.sum()), src)
    st = AU[AU.analysis.str.startswith("score store") & AU.budget.isin(["fa10", "fa20"])]
    assert st.fell_back.sum() == 0, "the text says the stored methods never fell back at 10 and 20 FA/h"
    tb = AU[(AU.dataset == "teams, testbed") & (AU.budget == "fa10")]
    for m, M in (("rf_ipudp", "Model"), ("rule", "Rule"), ("random", "Random")):
        put(f"fbTb{M}", intg(one(tb, method=m).fell_back), src)
    ZA = pd.read_csv(FN / "z1_zero_alarm.csv")
    src = "z1_zero_alarm.csv (zero-alarm rule, post hoc)"
    for ds, D in DS.items():
        r = one(ZA, dataset=ds, method="age", threshold_rule="zero-alarm", budget=10)
        share(f"zAge{D}", r, "share_ge3", src)
        put(f"zAge{D}FA", num(r.fa_per_hour), src, None, (r.fa_per_hour_lo, r.fa_per_hour_hi))
        diff(f"zAgeMinus{D}", r, "rf_minus", src)
    for app, A in APP.items():
        for m, M in (("cusum", "Cusum"), ("gru", "Gru")):
            for rule, R in (("registered", "Reg"), ("zero-alarm", "")):
                r = one(ZA, dataset=f"{app}, lab", method=m, threshold_rule=rule, budget=10)
                share(f"z{M}{A}{R}", r, "share_ge3", src)
                put(f"z{M}{A}{R}FA", num(r.fa_per_hour), src)
                diff(f"z{M}Minus{A}{R}", r, "rf_minus", src)
    SW = pd.read_csv(FN / "z2_swap.csv")
    src = "z2_swap.csv (call age kept, traffic swapped; post hoc)"
    for ds, D in DS.items():
        share(f"swap{D}", one(SW, dataset=ds, method="swapped"), "share_ge3", src)
        diff(f"swapMinus{D}", one(SW, dataset=ds, method="rf_ipudp - swapped"), "share_ge3", src)
        diff(f"swapMinusRandom{D}", one(SW, dataset=ds, method="swapped - random"), "share_ge3", src)
        put(f"swapDropped{D}", intg(one(SW, dataset=ds, method="swapped").dropped), src)
    BL = pd.read_csv(FN / "z3_block_size.csv")
    src = "z3_block_size.csv (testbed bootstrap unit; post hoc)"
    U = {"blocks of 50": "Fifty", "blocks of 100": "Hundred", "blocks of 200": "TwoHundred", "calls": "Call"}
    for u, W_ in U.items():
        for q, Q_ in (("share_ge3 rf_ipudp - random", "Random"), ("share_ge3 rf_ipudp - rule", "Rule"),
                      ("share_ge3 rf_ipudp", "Model")):
            r = one(BL, unit=u, quantity=q)
            put(f"blk{W_}{Q_}", num(100 * r.estimate, sign=Q_ != "Model"), src, None, (100 * r.lo, 100 * r.hi))
        put(f"blk{W_}Units", intg(one(BL, unit=u, quantity="share_ge3 rf_ipudp").resampled_units), src)
    NC = pd.read_csv(FN / "z4_nowcast.csv")
    src = "z4_nowcast.csv (detect the present, then alarm; post hoc)"
    for app, A in APP.items():
        g = NC[NC.dataset == f"{app}, lab"]
        r = g[g.threshold_rule == ("zero-alarm" if (g.threshold_rule == "zero-alarm").any() else "registered")].iloc[0]
        share(f"now{A}", r, "share_ge3", src)
        put(f"now{A}FA", num(r.fa_per_hour), src, None, (r.fa_per_hour_lo, r.fa_per_hour_hi))
        diff(f"nowMinus{A}", r, "rf_minus", src)
        diff(f"nowMinusRandom{A}", r, "minus_random", src)
        put(f"now{A}MAE", num(r.fps_mae), src + " (mean absolute error, fps)")
        put(f"now{A}Fell", intg(r.fell_back), src)


def model_settings():
    """Configurations of the secondary and temporal models, read from the code and the T7 settings file."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("t6", Path(__file__).with_name("48_temporal_baselines.py"))
    t6 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(t6)
    src = "48_temporal_baselines.py"
    put("gruContext", intg(t6.CTX), src + " CTX (rows)", 11)
    put("gruHidden", intg(t6.HID), src + " HID", 32)
    put("gruLR", f"{t6.LR:g}", src + " LR")
    put("gruBatch", intg(t6.BATCH), src + " BATCH", 256)
    put("gruEpochs", intg(t6.EPOCHS), src + " EPOCHS", 40)
    put("gruPatience", intg(t6.PATIENCE), src + " PATIENCE", 5)
    put("cusumRef", intg(t6.REF_WIN), src + " REF_WIN (rows)", 20)
    put("cusumMinRef", intg(t6.MIN_REF), src + " MIN_REF", 5)
    put("cusumK", num(t6.K_CUSUM, 1), src + " K_CUSUM", 0.5)
    T = pd.read_csv(FN / "t7_model_settings.csv")
    g = lambda m, p: one(T, model=m, parameter=p).value
    src = "t7_model_settings.csv"
    put("lrC", num(float(g("logreg (after standard scaling)", "C")), 1), src)
    put("lrIter", intg(float(g("logreg (after standard scaling)", "max_iter"))), src)
    put("hgbIter", intg(float(g("hgb", "max_iter"))), src)
    put("hgbRate", num(float(g("hgb", "learning_rate")), 1), src)
    put("hgbLeaves", intg(float(g("hgb", "max_leaf_nodes"))), src)
    put("hgbLeaf", intg(float(g("hgb", "min_samples_leaf"))), src)
    spec = importlib.util.spec_from_file_location("w1", Path(__file__).with_name("72_guaranteed_threshold.py"))
    w1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w1)
    put("crcCap", intg(w1.CAP), "72_guaranteed_threshold.py CAP (per hour)", 60)
    put("lttDelta", num(w1.DELTA, 1), "72_guaranteed_threshold.py DELTA", 0.1)


def constants():
    """Method constants, read from the code that applies them (not results)."""
    import importlib.util
    import qoe_common as Q
    spec = importlib.util.spec_from_file_location("x1", Path(__file__).with_name("77_testbed_feasibility.py"))
    x1 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(x1)
    P = Q.PRIMARY
    src = "qoe_common.py"
    put("cooldown", num(Q.COOLDOWN_S, 0), src + " COOLDOWN_S (s)", 5)
    put("wmax", num(Q.WMAX, 0), src + " WMAX (s)", 10)
    put("wmaxPlusOne", num(Q.WMAX + 1, 0), src + " WMAX + 1 (s)", 11)
    put("procTime", num(Q.PROCESSING_S, 3), src + " PROCESSING_S (s)", 0.083)
    put("startup", num(P.startup, 0), src + " PRIMARY.startup (s)", 10)
    put("onsetDropPct", num(100 * P.drop, 0), src + " PRIMARY.drop (%)", 40)
    put("onsetKeepPct", num(100 * (1 - P.drop), 0), src + " 1 - PRIMARY.drop (%)", 60)
    put("persist", num(P.persist, 0), src + " PRIMARY.persist (s)", 2)
    put("baseWin", num(P.base_win, 0), src + " PRIMARY.base_win (s)", 10)
    put("baseMin", num(P.base_min, 0), src + " PRIMARY.base_min (s)")
    put("baseFloorFps", num(P.min_base_fps, 0), src + " PRIMARY.min_base_fps (fps)", 10)
    put("recoverPct", num(100 * Q.RECOVER_FRAC, 0), src + " RECOVER_FRAC (%)", 80)
    import inspect
    import final_common as F
    put("labelShift", num(inspect.signature(F.s42.load_app).parameters["shift"].default, 0),
        "42_score_store.py load_app shift (s)", 1)
    put("tbDrop", num(min(x1.DROPS), 1), "77_testbed_feasibility.py DROPS (quality points)", 0.5)
    put("tbRecoverMargin", num(x1.DROPS[min(x1.DROPS)], 2), "77_testbed_feasibility.py DROPS", 0.25)
    put("tbBaseFloor", num(x1.FLOOR, 1), "77_testbed_feasibility.py FLOOR", 2.5)
    put("tbStep", num(1000 * x1.STEP, 0), "77_testbed_feasibility.py STEP (ms)", 60)
    put("primaryBudget", num(F.cv.RULES["fa10"], 0), "05_cv_eval.py RULES['fa10'] (FA/h)", 10)
    budgets = pd.read_csv(FN / "r1_operating_curve.csv").budget
    put("budgetLow", num(budgets.min(), 0), "r1_operating_curve.csv lowest budget (FA/h)", 1)
    put("budgetHigh", num(budgets.max(), 0), "r1_operating_curve.csv highest budget (FA/h)", 20)
    put("warnLead", num(Q.DW_SHARES[0], 0), src + " DW_SHARES[0] (s)", 3)
    put("warnLeadLong", num(Q.DW_SHARES[1], 0), src + " DW_SHARES[1] (s)", 5)
    spec4 = importlib.util.spec_from_file_location("t4", Path(__file__).with_name("46_decline_start.py"))
    t4 = importlib.util.module_from_spec(spec4)
    spec4.loader.exec_module(t4)
    put("declineFracPct", num(100 * t4.FRAC, 0), "46_decline_start.py FRAC (%)", 90)
    spec78 = importlib.util.spec_from_file_location("x1s2", Path(__file__).with_name("78_testbed_warning.py"))
    x1s2 = importlib.util.module_from_spec(spec78)
    spec78.loader.exec_module(x1s2)
    size = next(n for n in range(1, 100000) if x1s2.block(f"0/{n:05d}.json") == 1)
    put("tbBlock", intg(size), "78_testbed_warning.py block() (call numbers per block)", 100)
    put("folds", num(F.cv.K, 0), "05_cv_eval.py K", 5)
    put("draws", num(len(F.DRAWS), 0), "final_common.py DRAWS", 5)
    put("bootB", intg(F.B), "final_common.py B", 2000)
    put("rfTrees", intg(F.s42.RF_SETTINGS["n_estimators"]), "42_score_store.py RF_SETTINGS", 200)
    put("rfLeaf", intg(F.s42.RF_SETTINGS["min_samples_leaf"]), "42_score_store.py RF_SETTINGS", 5)


def feature_counts():
    import json
    U1 = pd.read_csv(FN / "u1_visibility.csv")
    put("featIPUDP", intg(one(U1, app="meet", view="full").features), "u1_visibility.csv (full view)", 32)
    AB = pd.read_csv(R / "ablation" / "ablation.csv")
    put("featRTP", intg(one(AB, app="meet", setting="rtp", variant="drop:all RTP", rule="fa10").n_features_dropped),
        "ablation/ablation.csv (RTP features)", 66)
    S1 = pd.read_csv(FN / "s1_receiver_stats.csv")
    put("featReceiver", intg(one(S1, app="meet", model="A: receiver statistics").features), "s1_receiver_stats.csv",
        42)
    meta = json.loads((FN / "x1_testbed" / "x1_step2_meta.json").read_text(encoding="utf-8"))
    put("tbFeatIPUDP", intg(meta["features"]["ipudp"]), "x1_testbed/x1_step2_meta.json", 20)
    put("tbFeatRTP", intg(meta["features"]["rtp"]), "x1_testbed/x1_step2_meta.json", 25)


def lengths():
    """Call lengths of the analysed vcaml calls (seconds on the label grid; needs the feature cache, QOE_CACHE)."""
    import final_common as F
    for app, A in APP.items():
        base, cids = F.load_base(app)
        n = np.array([base[c]["n"] for c in cids], float)
        put(f"len{A}", num(np.median(n), 0), "vcaml label grid (median s; feature cache)", 38 if app == "meet" else 56)
        put(f"len{A}Lo", num(np.percentile(n, 10), 0), "vcaml label grid (10th percentile s)")
        put(f"len{A}Hi", num(np.percentile(n, 90), 0), "vcaml label grid (90th percentile s)")
        # event-study inclusion (Fig. 3): calls with an onset and >= 5 control rows with a non-zero control std
        ES = pd.read_csv(FN / "event_study_b2000" / "event_study_calls.csv")
        inc = set(ES[ES.app == app].call_id)
        with_on = [c for c in cids if len(base[c]["on"])]
        assert inc <= set(with_on)
        put(f"esCalls{A}", intg(len(inc)), "event_study_b2000/event_study_calls.csv")
        put(f"esOnsets{A}", intg(ES[ES.app == app].onsets.sum()), "event_study_b2000/event_study_calls.csv")
        put(f"esLenIn{A}", num(np.median([base[c]["n"] for c in with_on if c in inc]), 0),
            "median length of included calls with an onset (s)")
        put(f"esLenOut{A}", num(np.median([base[c]["n"] for c in with_on if c not in inc]), 0),
            "median length of excluded calls with an onset (s)")
    lag = pd.read_csv(FN / "x1_testbed" / "x1_step2_lag.csv")
    put("tbLagOtherMax", num(lag[lag.lag_s != 0]["corr"].abs().max(), 2), "x1_testbed/x1_step2_lag.csv", 0.12)


def main():
    lengths()
    constants()
    vcaml()
    testbed()
    feature_counts()
    review()
    review2()
    model_settings()
    OUT.mkdir(exist_ok=True)
    head = ["% Generated by v2/79_paper_numbers.py from the result CSVs. Do not edit by hand.",
            "% A macro ending in CI is the 95% interval of the macro without it."]
    body = [f"\\newcommand{{\\{n}}}{{{v}}}" for n, v in MAC]
    names = [n for n, _ in MAC]
    assert len(names) == len(set(names)), "duplicate macro names"
    (OUT / "numbers.tex").write_text("\n".join(head + body) + "\n", encoding="utf-8")
    with open(OUT / "numbers_check.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(CHECK[0]))
        w.writeheader()
        w.writerows(CHECK)
    bad = [c for c in CHECK if c["match"] is False]
    print(f"{len(MAC)} macros; {sum(c['match'] is True for c in CHECK)} agree with the claims doc, {len(bad)} differ")
    for c in bad:
        print(f"  {c['macro']}: {c['value']} {c['ci']} (claims doc {c['claims_doc']} {c['claims_doc_ci']}) "
              f"<- {c['source']}")


if __name__ == "__main__":
    main()
