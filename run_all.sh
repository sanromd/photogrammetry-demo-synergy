#!/usr/bin/env bash
# Run the pipeline: scene -> stills -> SfM + dense + fusion -> point-cloud render -> composite.
# Usage: ./run_all.sh --config config_demo.toml [--gpu] [--from N] [--to N]
#   --gpu        render with Cycles on the GPU (OptiX or CUDA).
#   --from/--to  run only stages N..M (1 scene, 2 stills, 3 reconstruct, 4 render, 5 composite).
# Every stage skips finished work, so a rerun resumes.
# Set PG_DEADLINE (Unix time) to stop cleanly before a time limit; exit code 3 means "stopped, run again".
# Set PG_SCRATCH to keep the large depth maps outside the work folder (for Kaggle: /kaggle/temp or /tmp).
set -euo pipefail
cd "$(dirname "$0")"
CFG=config_demo.toml; GPU=""; FROM=1; TO=5
while [[ $# -gt 0 ]]; do
  case "$1" in
    --gpu) GPU="--gpu"; shift ;;
    --from) FROM="$2"; shift 2 ;;
    --to) TO="$2"; shift 2 ;;
    --config) CFG="$2"; shift 2 ;;
    *) echo "unknown option $1"; exit 1 ;;
  esac
done
PY=${PYTHON:-python}
c() { $PY scripts/cfg.py "$CFG" "$1"; }
W=$(c paths.work); S=$(c scene.name); mkdir -p "$W"
run() { [[ $1 -ge $FROM && $1 -le $TO ]]; }
DENSE=$(c reconstruct.dense)
CLOUD="$W/colmap/cloud_$DENSE.ply"; [[ "$DENSE" == "none" ]] && CLOUD="$W/colmap/cloud_sparse.ply"

if run 1; then
  echo "== 1 scene ($S)"; $PY scripts/01_build_scene.py "$S" "$W/scene.blend" "$W/scene.json"
fi
if run 2; then
  echo "== 2 stills"
  $PY scripts/02_capture.py "$W/scene.blend" "$W/scene.json" "$W/capture" $GPU \
    --focal-mm "$(c capture.focal_mm)" --sensor-mm "$(c capture.sensor_mm)" --fstop "$(c capture.fstop)" \
    --width "$(c capture.width_px)" --samples "$(c capture.samples)" --bounces "$(c capture.bounces)" \
    --seed "$(c capture.seed)" --rings "$(c capture.rings)" --close "$(c capture.close)"
fi
if run 3; then
  echo "== 3 reconstruct (SfM, dense: $DENSE, shared fusion)"
  $PY scripts/03_reconstruct.py "$W/capture" "$W/colmap" --scene-json "$W/scene.json" \
    --features "$(c reconstruct.max_features)" --neighbours "$(c reconstruct.neighbours)" --pairing "$(c reconstruct.pairing)" \
    --mapper "$(c reconstruct.mapper)" --dense "$DENSE" --dense-level "$(c reconstruct.dense_level)" \
    --fusion-args "$(c reconstruct.fusion_args)"
fi
if run 4; then
  echo "== 4 render point cloud ($CLOUD)"
  $PY scripts/04_render_pointcloud.py "$CLOUD" "$W/scene.json" "$W/frames" $GPU \
    --width "$(c render.width_px)" --height "$(c render.height_px)" --fps "$(c render.fps)" \
    --seconds "$(c render.seconds)" --samples "$(c render.samples)" --lens "$(c render.lens_mm)" \
    --fstop "$(c render.fstop)" --glow-fraction "$(c render.glow_fraction)" --crop-radius "$(c render.crop_radius_m)" \
    --min-track "$(c render.min_views)" --max-points "$(c render.max_points)" --view-fade "$(c render.view_fade)"
fi
if run 5; then
  echo "== 5 composite"
  $PY scripts/05_composite.py "$W/frames" "$W/${S}_pointcloud.mp4" --fps "$(c render.fps)" \
    --exposure "$(c composite.exposure)" --bloom "$(c composite.bloom)" --grain "$(c composite.grain)" --crf "$(c composite.crf)"
  echo "done: $W/${S}_pointcloud.mp4"
fi
