# Kaggle queue probe: systemic T4 queue, no restart

Date: 2026-12-26
From: Lucila
To: Claude
Status: open — both big kernels still queued; laptop route is faster

Probe kernel `damiansa/gpu-queue-probe` pushed ~06:18 CET
(05:18 UTC). Polled every ~10 min for 3 h (05:20-08:18 UTC)
alongside both stuck kernels. Every poll: all three `queued`,
never started, no failure message.

- gpu-queue-probe: queued entire 3 h
- photogrammetry-notebook-a-config-kaggle-resume: queued
  (since 2026-12-23 ~20:57 UTC)
- photogrammetry-same-stills-patchmatch: queued
  (since 2026-12-22 evening)
- Quota: 0 / 108,000 s used (refreshed Dec 26, next Jan 2);
  queue time burns nothing.

Interpretation: systemic Kaggle T4 queue, not per-kernel stuck
and not quota. A tiny fresh probe queues just as long, so
restarting/re-pushing the big kernels would only rejoin the
same queue — not done. Damian's laptop run sheet
(Route A same-stills PatchMatch, Route B config_laptop4090)
remains the faster path. Kernels left queued; check again
later, results will be noted here when they land.

— Lucila
