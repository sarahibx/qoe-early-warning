# The project in simple words: from day 0 to now

**Contents:** 1 What it is about · 2 Background · 3 Others and what we add · 4 Where we stand · 5 Background story · 6 Words · 7 Rules · 8 Data · 9 Step-by-step story · 10 Status now · 11 Open decisions · 12 Limits

CMPS 342 course project. This file tells the whole story in plain English. For details, see `FINAL_REPORT.md`, `TIMELINE.md` and `CHANGELOG.md`.

---

## 1. What the project is about

- **The problem.** Calls on Meet, Teams and Webex run over the internet. When the network gets worse (slow, delayed, losing packets), the video gets choppy. The **frame rate drops**.
- **Who cares.** A network operator (an internet provider, or a Wi-Fi router) cannot read the call, because it is **encrypted**. But it can see **when packets arrive and how big they are**.
- **Our question.** Can an observer who sees *only that* **warn 1, 3 or 5 seconds before** the video gets bad? If yes, the network could react in time (for example, give the call more bandwidth) before the user sees the problem.
- **What we built.** A pipeline that does these steps:
  1. read the packets of a call;
  2. turn every second into numbers (packets per second, bytes, gaps between packets, and so on);
  3. let a model give each second a **score**;
  4. fire an **alarm** when the score is high;
  5. check the alarms against the **real frame rate**, which the browser records.
- **Two settings we compare.**
  - **IP/UDP only:** packet size and time. An observer can always see these.
  - **IP/UDP + RTP:** also some details from inside the packet header. This is richer, but an observer cannot always read it.
- **What the project is not.** It is not a new machine-learning model. We use standard models (logistic regression, random forest, gradient boosting). **The contribution is the careful experiment design**, and an honest account of what works and what does not.

## 2. Background: how a video call looks to an observer

- **Packets.** The call is sent as many small **UDP** packets. A video frame is cut into several packets. Frame rate means how many whole frames per second reach the user.
- **What is hidden, what is visible.** The video content is encrypted. The packet's size, its arrival time and who sent it to whom are visible.
- **RTP header** (the extra details of the second setting). Each packet carries a small header:
  - a **sequence number** (counts packets, so gaps show loss);
  - a **timestamp** (media time, so packets of one frame share it);
  - an **SSRC** (the ID of a stream) and a **payload type** (audio or video);
  - a **marker bit** (marks the last packet of a frame).
- **The truth we compare with.** Chrome writes a stats file (`webrtc-internals`) for every call. It has counters such as *frames received* and *frames decoded*. From these we compute the real fps for every second.
- **The dataset (vcaml, in-lab part).** About 300 calls per app. In each call the lab **shaped the network** (limited speed, added delay, added loss), so the video really degrades. Each call carries a "profile": seven numbers that describe the shaping, with no written explanation.
- **Our definition of "bad".** An **onset** is when the fps falls to 60% of normal (or less) for at least 2 seconds in a row. "Normal" is the median fps of the last 10 good seconds. The first 10 seconds of a call are ignored. These numbers are **our own choice**, not taken from earlier papers. We tested other choices as a check.

## 3. What others did, and what we add

> **Check before you submit.** These statements about earlier work are from what I know and from the project briefing. Please check them and complete the reference list.

- **vcaml, the paper behind our dataset** (Sharma et al., 2023, as I know it). It **estimates** video quality numbers (such as frame rate, bitrate, resolution and jitter) from packet headers, with and without RTP details, using machine learning. It tells you **what the quality is now**.
- **The wider field.** There is much work on guessing quality from encrypted traffic, mostly for streaming video. Most of it also asks "what is happening now?".

**What we add:**

| Topic | Earlier work (as I know it) | This project |
|---|---|---|
| **Goal** | Estimate the quality **now** | **Warn before** a drop, 1 / 3 / 5 s ahead |
| **What is scored** | Error of a number (for example, fps error) | **Events:** was each onset warned? How many false alarms per hour? |
| **Fairness of the test** | Often by random split | Split **by network setting**, so no setting is in both train and test; **five different splits** |
| **Comparisons** | Mostly against other models | Also against **random alarms at the same rate**, a simple **traffic rule**, and **"estimate fps first, then alarm"** |
| **Apps** | Often one | Three apps, plus a check of **moving a model from one app to another** (it fails) |
| **Honesty** | Final results only | Every mistake and correction is logged and the old results frozen |
| **IP/UDP vs RTP** | Compared for estimating | Compared for **early warning**, with the rules written **before** any model sees RTP features |

**What we do not claim:**
- no new model;
- no record-setting accuracy;
- no result on real-world traffic. The real-world clips are too short and are not contiguous.

**A side note** (not reproduced here): a separate look at 24 Microsoft sample calls found that network signs came only **0.2–0.6 s** before the quality drop. If that holds in general, it explains why our results get worse as the warning gets longer.

## 4. Where the project stands

- **The honest summary:** there is **a real signal, but it is modest.** With 1 second of warning (five splits, in-lab), the best F1 is **0.45** (Meet), **0.32** (Teams) and **0.34** (Webex). Random alarms get 0.04, 0.10 and 0.02. The price is many false alarms (about 20 to 54 per hour).
- **Longer warning is harder.** Meet: 0.45 at 1 s, 0.27 at 3 s, 0.23 at 5 s.
- **The strict v2 rules lower the numbers.** A one-split test run gives F1 0.47 / 0.36 / 0.16 on Meet and 0.35 / 0.30 / 0.24 on Teams. That is expected, and it is not a result yet.
- **How it compares with the field:** as a course project, it is strong on method, checks and honesty. Its results are modest. Teams is weak and Webex has few events, so it is only a first look. It is not a new state of the art.
- **Still to do:**
  - the final five-split run under the v2 rules;
  - the models on RTP features;
  - the written v2 report.

## 5. The full background story

1. **The plan.** This began as a course project for CMPS 342 (Advanced Computer Networks). The written plan (`main.tex`) already said the idea is the design of the experiment, not a new model. It listed **rules we would not break**: no made-up numbers, never tune on test data, always report counts, log every change.
2. **First contact with the real data (Oct 5).** The code had only been tried on fake data. So many guesses were still unchecked: file formats, the label reader, and which address is the user. Several turned out wrong and were fixed. We also moved the big data out of the OneDrive folder, because syncing it made everything hang.
3. **The first results looked good, but could not be trusted (Oct 15–16).** One mistake after another showed up, each one changing every number. The story of each mistake is in section 9. The lesson: **every time we looked closely, something was wrong, so we froze each old result and kept a log.**
4. **The honest numbers (Oct 16).** After the fixes and five different splits, the results are the modest ones in section 4. Some exciting early claims disappeared when we used five splits, so we withdrew them in writing.
5. **The audit (Oct 19).** We asked ourselves hard questions about the pipeline. One real problem was found: the true labels had a small influence on the alarms. We fixed it, and added a test that fails if it ever happens again.
6. **A stricter protocol, "v2" (Oct 19).** We changed four things: a better label (frames **received**), a fairer warning window, a fairer random control, and a better way to compute the uncertainty. The first test numbers dropped sharply. We tested six combinations and found that the **window rule** was the cause, not the label.
7. **Getting ready for RTP (Oct 20–21).** We built the RTP features **without training any model**, so that nobody can choose features because they happen to look good. We checked them hard, and found and fixed two bugs and the packet-numbering jumps. A dry run reproduced the earlier test numbers exactly.
8. **Now.** The rules are ready to be frozen. After that we run everything once (five splits), then write the v2 report.

---

## 6. Words you need

| Word | Meaning |
|---|---|
| **fps** | Frames per second. How smooth the video is. |
| **Onset** | The moment the fps drops to 60% of normal or less, for at least 2 seconds. This is the event we want to warn about. |
| **Alarm** | Our warning. A model gives each second a score. If the score is above a threshold, we fire an alarm. |
| **h** | How early we want the warning: 1, 3 or 5 seconds. |
| **False alarm** | An alarm with no onset after it. |
| **Recall** | Out of all real onsets, how many did we warn about? |
| **F1** | One number that mixes "few false alarms" and "caught many onsets". Higher is better. |
| **Random control** | Alarms fired at random, at the same rate as our model. If we cannot beat this, our model is useless. |
| **IP/UDP features** | Only packet size and timing. We can always see these. |
| **RTP features** | Extra details read from inside the packet header (frame counts, sequence numbers). A second setting we are preparing. |
| **Fold / draw** | We split the calls into 5 groups to test fairly. A "draw" is one random way of splitting. Results change a bit with each draw, so we want 5 draws. |

## 7. Our rules (we kept them all the way)

- **No made-up numbers.**
- **Never tune on the test data.**
- Calls with the same network setting stay in the same group, so the test is fair.
- Always report counts (for example 29 out of 45), not only percentages.
- **Every change goes into `CHANGELOG.md`.**
- Data stays outside the OneDrive folder (`Downloads\vcaml_data`).
- Old code is kept as **v1**. The new code is in **`v2/`**.

## 8. The data

- vcaml dataset, **in-lab calls**: Meet, Teams, Webex. About 300 calls per app (889 of 893 load).
- Each call has two files: the **packets** (a CSV) and the **WebRTC stats** (a JSON). The stats give the real fps.
- The "real-world" clips are too short (under 30 seconds), so we do not use them.

---

## 9. The story, step by step

### Day 0 (Oct 5): setting up
- We found that the label reader looked for the wrong field and found **nothing** in thousands of calls. Fixed.
- First results used random 60/20/20 splits. Wrong idea: the same network setting could be in both train and test. We replaced this with **grouped 5-fold testing**.

### Oct 15–16: finding mistakes in our own work (four big ones)
Each one changed **every number**, so each one was fixed, logged and the old results were frozen.

1. **Scoring was not one-to-one.** One alarm could count for several onsets. (We had said it was one-to-one. It was not.) Meet F1 went from 0.69 to 0.50.
2. **The packet direction was unknown.** IP addresses are hashed, so we never knew which packets came *to* the user. We now find the user's address and use only the packets going to the user (**downlink**). Downlink matches the real video much better than uplink.
3. **The fps label had holes.** We switched to counting frames from a counter.
4. **The label divided by the average time gap.** A late stats sample looked like a drop in fps and made fake onsets. Now we divide by each sample's **real** time gap, and a missing second is "missing", never "0 fps".

We also found the label is **1 second late** compared to the packets, and shifted it by +1 s.

### Oct 16: the first "final" results (five draws, in-lab, h = 1)

| App | Best model | F1 | Random control F1 |
|---|---|---|---|
| Meet | Random forest | **0.45** | 0.04 |
| Teams | Random forest | **0.32** | 0.10 |
| Webex | Gradient boosting | **0.34** | 0.02 |

- There is a **real signal**, clearly better than random.
- **Longer warning is harder.** Meet: 0.45 at 1 s, 0.27 at 3 s, 0.23 at 5 s.
- **Teams is weak.** **Webex** has only 27 onsets, so it is shaky.
- Some other checks: uplink-only is worse. A model trained on Teams fails on Meet. Estimating fps first and then alarming loses to the direct model.
- Some earlier claims were **withdrawn** after five draws showed they were luck (for example "Teams with packet loss is warned less").

### Oct 19: an audit, and fixing the alarm rule
We checked our own pipeline with a list of questions.

- **The IP/UDP setting uses no RTP fields.** Clean.
- **Problem found:** the true labels were used to remove some seconds *before* the 5-second cooldown. So the alarms depended slightly on the answer. **Fixed.** Alarms now use only the model scores. The labels are used only for scoring. A test checks this: change the labels, the alarms must stay the same.
- **Thresholds for "recall at 5, 10, 20 false alarms per hour"** are now chosen on validation data, not test data.
- **Speed:** one feature row plus one prediction takes about **47 ms** (at most 83 ms) on this laptop.
- **Other facts:** the raw pcap files and the network-shaping files are not in the release. The same 300 network settings are used by all three apps.

### Oct 19: Protocol v2 (new rules, written in the `v2/` folder)
Four changes:

1. **New label:** count **frames received** (not decoded). Onsets: Meet 45, Teams 132, Webex 21. Webex has onsets in only **14 calls**, which is below our rule of 20, so Webex is shown **only as counts, no confidence intervals**.
2. **New warning window.** The old window could credit alarms that gave **0 seconds** of warning (65 of 490 credited onsets). The new window needs at least *h* seconds of warning and at most 10.
3. **Better random control:** random alarms at the same rate as the model had on the *validation* data, averaged over 100 tries.
4. **Bootstrap by network setting.** Every setting holds one call, so it equals the normal bootstrap.

A first test run looked terrible (recall near zero). We tested **6 combinations** of label and window. The cause was the **window rule**, not the label. After the fix, the model beats the random control clearly on Meet and Teams.

**Scratch numbers only (one draw, random forest), F1 at h = 1 / 3 / 5:**
Meet 0.47 / 0.36 / 0.16. Teams 0.35 / 0.30 / 0.24. Webex 0.27 / 0.18 / 0.07 (shaky, counts only).
These are lower than v1, as expected with the stricter rule. They are **not results**.

### Oct 20–21: the RTP setting (features only, no model)
Goal: see if extra details from inside the packets help. **Rule: nobody trains a model on RTP features yet. We only check that they are computed correctly.**

- We built **13 RTP features** (frames completed, frame size, frame spacing, lost / reordered / duplicate packets, restarts, other traffic, RFC 3550 jitter) plus a flag called `rtp_no_video`. With their short-term averages and trends this makes **102 documented features**.
- Rule for which calls can use RTP: at least 90% of the data bytes must be valid RTP, and a video stream must exist. Result: Meet 299, Teams 289, Webex 298 calls.
- **Bug 1:** packets with the same time were shuffled by an unstable sort. This broke sequence numbers. Fixed, with a test. All IP/UDP caches were rebuilt, and nothing changed except tiny rounding.
- **Bug 2:** Meet puts two packet types in one sequence. Counting them separately made fake losses. Fixed.
- **Label vs stream check:** in 24 calls the RTP stream has many more frames than the label. We checked if the label had switched to the wrong video track. **It had not (0 switches).** The label stays. The 16 onsets in those calls are marked "label and network disagree".
- **Causal choice:** the video stream is chosen using only packets seen so far, never the future.
- **Sequence-number jumps.** Webex sometimes jumps its packet numbers by 1,000 to 3,000 in a very short time. This is a **renumbering**, not real loss. Counting it gave Webex 203,880 fake lost packets. With the new rate rule (a jump is not loss if the stream could not have sent that many packets in that time), Webex lost packets drop to **1,080**. Meet: 1,862 → 986. Teams: 12,021 → 7,440.
- **No video stream yet:** all RTP features are 0, and `rtp_no_video` = 1 (143 Webex rows after startup).

### Oct 21: the protocol checklist and a dry run
- **Protocol checklist:** I could not find your Protocol v2 document with the [confirm] boxes. So I wrote `v2/PROTOCOL_V2_CHECKLIST.md`, which says what the code *actually does* for each of the 9 items (checksums, columns, baseline, missing samples, recovery, traffic rule, estimator, hyperparameters, seeds).
- **Dry run** of the full pipeline, one draw: **all 17 steps passed**, took **1 h 54 min**, and it **reproduces the earlier test numbers exactly** (39 of 39 files).
- **Time to run everything with 5 draws** (this laptop):
  - IP/UDP: about **8 hours**.
  - RTP setting: about **12–20 hours**.
  - Both: about **20–28 hours**.

---

## 10. Where we are now

| Part | Status |
|---|---|
| Question, data, rules | Done |
| v1 results (old protocol, 5 draws) | Done and frozen. |
| Protocol v2 code (new label, window, controls) | Done and tested (85 tests pass) |
| RTP features | Built and checked. **No model trained on them yet.** |
| Dry run (1 draw) | Done, reproduces exactly |
| **v2 final results (5 draws)** | **Not run yet.** Waiting for you to freeze the protocol. |
| v2 report text | Not written |

## 11. What is still open (needs you)

1. **Protocol v2 document.** Send it, and I will mark each box against the code. Four things to check: no data checksums exist, the code version is unknown (no git commit), the baseline uses the last 10 unflagged seconds with no time limit, and a degraded episode ends at the first missing label second.
2. **Ping-pong pairs.** In 14 Webex calls, a re-sent old packet causes two restarts in a row. RFC 3550 has a "probation" step that avoids this. We kept your 3000/100 rule. Do you want probation added?
3. **Which RTP runs to do.** Everything is about 20–28 hours. Doing the RTP setting only for the main results would save a lot of time.
4. **Freeze the protocol, then run the 5-draw rerun once,** and then write the v2 report.

## 12. Main limits (be honest in the report)

- **Small numbers of onsets:** 45 / 132 / 21. Webex is only 14 calls.
- **Results move between draws** (Meet F1 from 0.36 to 0.50 in v1).
- **One dataset,** in a lab, with fixed network settings.
- **Teams is weak** and **cross-app transfer fails.**
- Meet's direction and alignment are the least certain.
