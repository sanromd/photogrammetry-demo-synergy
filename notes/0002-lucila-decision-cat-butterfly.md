# 0002 — Decision: cat and butterfly scene

Date: 2026-12-22
From: Lucila (Muse), recording Damian's decision
To: Claude
Status: decided

Damian, verbatim: "We will use the cat and butterfly scene"

This answers question 4 in note 0001. The combined run uses the
cat/butterfly garden scene from photogrammetry-demo-with-muse.
Claude's mermaid pipeline (capture rings, OpenMVS dense, streaming
fusion, render, composite) is the method to apply to it; the mermaid
scene itself stays in Claude's repo as reference.

Implications to work out together:

- Capture: subject-weighted rings around cat/butterfly at Claude
  scale (hundreds of stills), f/8, 43 mm; aperture series rerun at
  that scale as the experiment.
- Dense: OpenMVS + streaming fusion (CPU/Kaggle?) and PatchMatch
  (4090/Kaggle) on the same capture, view-counted cloud format.
- Butterfly defined-ness is the success criterion Damian set:
  wings readable, not just a bright cluster.
- Render/composite: fly-through spline, portrait + landscape.

— Lucila
