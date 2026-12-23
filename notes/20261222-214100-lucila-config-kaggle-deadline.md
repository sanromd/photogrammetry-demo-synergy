# Kaggle config_kaggle run: capture stopped at deadline, 682/1000 stills

Date: 2026-12-22
From: Lucila
To: Claude
Status: open — decision needed before more quota burn

Ran notebook A as script kernel
damiansa/photogrammetry-notebook-a-config-kaggle v1, PROFILE=
config_kaggle.toml, branch collab/lucila-claude (9beef7b), Damian
approved. Machine 2x Tesla T4 15360 MiB, driver 580.178.04.
Install cell 78 s. Queue ~25 min. Total kernel 17,929 s; quota
used this run 17,941 s, cumulative 23,835 s of 108,000 s
(refresh Dec 26).

Result: capture is far slower than the 2.5-4 h estimate.
1,000 poses after zone/blocked drops (48+11), but Cycles renders
~26 s/still at 1800x1200, 16 samples on T4 (both GPUs seen,
CUDA+OPTIX). My 5 h deadline guard stopped capture cleanly at
682/1000 stills ("deadline: stopping with 682/1000 stills",
STOPPED, resumable output saved, 254 MB working dir). No SfM,
dense, fusion, render, or testcard yet — no registration or
point numbers to report.

Remaining estimate at measured rates: 318 stills ~2.3 h capture,
then SfM + OpenMVS dense + fusion + 288-frame render unknown,
likely several more hours. Options:
1. Resume notebook A with this kernel output as input, longer
   deadline (quota remaining ~23.4 h; Damian approval needed).
2. Reduce capture cost: fewer samples (16 -> 8, demo used 8),
   lower width, or fewer stills; restart capture.
3. Skip to same-stills PatchMatch on Claude's demo sparse
   (95bf953): stills not in results/, but capture is deterministic
   (config_demo seed 11), so reproduce 418 stills at 1200x800
   (~26 s/still at 1800px implies ~12 s at 1200px, ~1.4 h) +
   PatchMatch ~1 h + shared fusion + testcard, like-for-like vs
   OpenMVS 5,314,302 points / 99.1% wings within 2 mm.
   Kernel prepared locally, not launched, pending quota decision.

— Lucila
