# References: status (P4)

Checked on 2026-11-21. "Checked" means the record was opened on the publisher's DOI record (Crossref) or on the page
named, and authors, title, venue, year and pages were taken from it.

## In `refs.bib` (checked)

| Key | Work | Checked against |
|---|---|---|
| chang2022tale | Chang et al., IEEE/ACM ToN 30(5), 2343-2358, 2022 | Crossref 10.1109/TNET.2022.3171467 |
| michel2022zoom | Michel et al., IMC 2022, 244-260 | Crossref 10.1145/3517745.3561414 |
| sharma2023vcaml | Sharma et al., IMC 2023, 485-500 (vcaml) | Crossref 10.1145/3618257.3624828 |
| vcamlrepo | vcaml code and datasets (no licence stated) | github.com/noise-lab/vcaml |
| sidorov2025sensors | Sidorov et al., Sensors 25(4), 1009, 2025 | Crossref 10.3390/s25041009 |
| yan2018freezing | Yan et al., ADHOCNETS 2018, LNICST, 292-301 | Crossref 10.1007/978-3-030-05888-3_27 (**2018**, not 2019 as in the progress reports) |
| gurses2026transport | Gurses et al., JNSM 34(3), art. 97, 2026 | Crossref 10.1007/s10922-026-10076-z. The Crossref abstract names no application or horizon; the full text (behind a sign-in) was checked by the authors on 2026-11-24: Google Meet, client statistics matched to freezes in the same second. Table I and Sec. II follow it. |
| mazhar2018realtime | Mazhar and Shafiq, IEEE INFOCOM 2018, 1331-1339 | Crossref 10.1109/INFOCOM.2018.8486321 (checked 2026-11-24) |
| gutterman2019requet | Gutterman et al., MMSys 2019, 48-59 (Requet) | Crossref 10.1145/3304109.3306226 (checked 2026-11-24) |
| bronzino2019inferring | Bronzino et al., POMACS 3(3), 1-25, 2019 | Crossref 10.1145/3366704 (checked 2026-11-24) |
| macmillan2021measuring | MacMillan et al., IMC 2021, 229-244 | Crossref 10.1145/3487552.3487842 (checked 2026-11-24) |
| song2024concurrent | Song et al., IEEE ISM 2024, 63-70 | Crossref 10.1109/ISM63611.2024.00015 |
| song2026one | Song et al., IEEE Trans. Netw. 34, 2589-2604, 2026 | Crossref 10.1109/TON.2025.3649980 |
| khairy2024mmsys | Khairy et al., MMSys 2024 challenge, 339-345 | Crossref 10.1145/3625468.3653068 |
| mmsysrepo | Challenge repository (testbed and emulated data) | github.com/microsoft/RL4BandwidthEstimationChallenge |
| yi2025domino | Yi et al., IMC 2025, 835-850 (Domino) | Crossref 10.1145/3730567.3764434 |
| rfc3550, rfc3711 | RTP (2003), SRTP (2004) | Crossref 10.17487/RFC3550, 10.17487/RFC3711 |
| breiman2001rf | Breiman, Machine Learning 45(1), 5-32, 2001 | Crossref 10.1023/A:1010933404324 |
| pedregosa2011sklearn | Pedregosa et al., JMLR 12(85), 2825-2830, 2011 | jmlr.org/papers/v12/pedregosa11a.html |
| page1954cusum | Page, Biometrika 41(1-2), 100-115, 1954 | Crossref 10.1093/biomet/41.1-2.100 |
| cho2014gru | Cho et al., EMNLP 2014, 1724-1734 | Crossref 10.3115/v1/D14-1179 |
| schuirmann1987tost | Schuirmann, J. Pharmacokinet. Biopharm. 15(6), 657-680, 1987 | Crossref 10.1007/BF01068419 |
| angelopoulos2022crc | Angelopoulos et al., Conformal Risk Control, arXiv:2208.02814 | arxiv.org (the ICLR page needs a sign-in; cited as the preprint) |
| angelopoulos2025ltt | Angelopoulos et al., Ann. Appl. Stat. 19(2), 1641-1662, 2025 | Crossref 10.1214/24-AOAS1998 |
| holm1979 | Holm, Scand. J. Statist. 6(2), 65-70, 1979 (JSTOR 4615733; no DOI) | two independent records agree (bibbase.org record with the JSTOR link; Wikipedia's citation). The JSTOR page itself did not load, so this one is not checked against the publisher. |

22 entries. The target is about 25-35. Informal notes (licence remarks, where an entry was checked) were removed from `refs.bib` after a review of the draft; they are kept in this table only.

## Not yet checked (not in `refs.bib`)

- Purdue dataset: not cited until the authors confirm permission.
- ITU-T P.910 / P.808 (the testbed's quality scores are said to correlate with these subjective scales): only if the
  datasets section cites them.

## Candidates from the 2024-2026 search, for the authors to decide (not cited)

Four web searches (QoE from encrypted video-call traffic; WebRTC passive measurement at IMC/PAM; forecasting and early
warning at MMSys/NOSSDAV; TNSM). This was not a full scan of the IMC, PAM, MMSys, NOSSDAV, CoNEXT, INFOCOM or TNSM
programmes; a scan of those tables of contents is still advisable.

| Work | What it does | Relevance | Opened |
|---|---|---|---|
| Berger, Sterenson, Birman, Hadar, "Video QoE Metrics from Encrypted Traffic: Application-agnostic Methodology", arXiv:2504.14720, 2025 | frame rate and PIQE class of WhatsApp calls from encrypted traffic (present state) | present-state estimation, new application | yes (arXiv page) |
| Sidorov, Hadar, "Learning QoE from Packet-Level Measurements in Encrypted Video Conferencing Traffic", arXiv:2601.06862, 2026 | BRISQUE and MOS of WhatsApp and Zoom calls from packet sizes (present state) | present-state estimation | yes (arXiv page) |
| Gottipati, Khairy, Mittag, Gopal, Cutler, "Offline to Online Learning for Real-Time Bandwidth Estimation", IEEE ICC 2025, 1213-1218, DOI 10.1109/ICC52391.2025.11161737 | bandwidth estimation from the challenge team | context for the testbed's sender policies | Crossref record only |
| IFIP Networking 2026, paper 1571275272 (dl.ifip.org) | early warning from 5G radio telemetry (from the search summary) | early-warning framing, operator view | PDF did not render; title not confirmed |
| "Measurement-Driven Early Warning for Resilient 5G NSA Railway Networks", arXiv:2511.08851 | early warning as time-series classification, seconds ahead | framing only, other domain | search summary only |
