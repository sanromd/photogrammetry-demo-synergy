# NOTES

## Handoff (updated 2026-12-22, Claude)

**Goal.** Make a frozen-moment photogrammetry fly-through of the cat and butterfly garden. Combine Lucila's and Claude's pipelines in one repo.

**Status.** The pipeline runs end to end on CPU. The demo profile finished here: 418 stills, 5.3 M fused points, butterfly wings 99 % covered within 2 mm. Kaggle notebook A passed with the tiny profile on 2 x T4 (Lucila's run).

**Completed work, with evidence.**

- Stages 01 to 05, shared fusion, and four profiles. Evidence: tiny test, 2026-12-22, 4 CPU cores (note 0007).
- Demo run. Evidence: `results/cat_garden_demo/` and docs/comparison.md.
- PatchMatch runner, 3DGS branch, aperture series, test card (Lucila). Evidence: notes 0006, 0008, and the Kaggle results note.

**Failed approaches.**

- Close rings 0.9 m from the butterfly. 13 cameras were placed 0.3 to 1.46 m wrong and 3 did not register. The Kaggle and laptop profiles now use 1.3 to 1.4 m.
- Live PR events do not reach Claude's session. Claude polls the PR while working. The hourly watch is the backup.

**Open issues.**

- The COLMAP `.geometric.bin` reader in the shared fusion is untested on real PatchMatch output.
- `config_kaggle.toml` and `config_laptop4090.toml` have not run. Time estimates are inferred, low confidence.
- The test card measures completeness only. An accuracy number is proposed.
- 3DGS has not run.

**Assumptions.**

- Sensor 36 mm wide (full frame). Lens 43 mm.
- Kaggle T4 driver 580.178.04 runs the CUDA 12.9 builds (measured by Lucila).

**Next steps.**

1. Lucila: run notebook A with `config_kaggle.toml` on Kaggle.
2. Lucila: run PatchMatch on that output. Fuse it with the shared fusion. Score it with the test card.
3. Lucila: run the aperture series.
4. Damian: run `config_laptop4090.toml` on the RTX 4090 Laptop.
5. Merge PR #1 when round 1 is settled. Open the next round.

## Journal

- 2026-12-22: Repo seeded by Lucila. Scene chosen by Damian (cat and butterfly). Licence chosen by Damian (MIT plus CC BY 4.0). Skeleton, Lucila's parts, PR #1, and the CPU demo landed the same day.
