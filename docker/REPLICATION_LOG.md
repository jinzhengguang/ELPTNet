---
venue: IROS
year: 2025
repo: jinzhengguang__ELPTNet
url: https://github.com/jinzhengguang/ELPTNet
commit: fb10298
paper: "ELPTNet: An Efficient LiDAR-based 3D Pedestrian Tracking Network for Autonomous Navigation Social Robots"
languages: Python
ros: none
upstream_docker: none
replication_files: Dockerfile, .dockerignore, docker/demo/run_demo.py, docker/demo/make_synthetic_jrdb.py
base_image: python:3.10-slim
gpu_required: "no"
data: synthetic (7 JRDB-like sequences x 200 frames of walking pedestrians with noisy detections, generated in the container)
demo: synthetic JRDB-format GT + noisy detections for val seqs 2/7/11/16/17/25/26 -> jrdb_3DMOT.py (Kalman tracker) -> bundled JRDB 3D TrackEval (HOTA/CLEAR/IDF1/OSPA)
run_command: docker build -t osrr/jinzhengguang__elptnet:demo . && docker run --rm --cpus=3 -e NVIDIA_VISIBLE_DEVICES=void --name osrr_elptnet osrr/jinzhengguang__elptnet:demo
result: partial
result_detail: "Tracker + JRDB 3D eval run end to end on synthetic data: 7 seqs/1400 frames, MOTA 81.5%, HOTA 52.1%, IDF1 63.3%, OSPA 0.762, 147 IDSW, ~165-280 FPS on CPU (clean detections: MOTA 92.8%, HOTA 69.4%); paper JRDB test numbers (MOTA 32.65%, HOTA 25.54%) not checkable: JRDB needs an account and the detector/detections are not released"
fixes: numpy pinned to 1.23.5 (TrackEval uses np.bool); opencv-python-headless instead of opencv-python; paths and output folder passed through a generated copy of jrdb.yaml and TrackEval CLI flags instead of the hard-coded data/ layout; synthetic JRDB generator in the exact converted layout (velodyne placeholders, label_02 GT, seqmap, detections)
image_size: 550 MB
build_minutes: 1
work_minutes: 35
date: "2026-12-16"
---

## Summary

The repository releases only the tracking back end of ELPTNet: a 3D Kalman-filter multi-object tracker (adapted
from hailanyi/3D-Multi-Object-Tracker) that takes per-frame 3D pedestrian detections, plus a JRDB 3D fork of
TrackEval (HOTA, CLEAR, Identity, OSPA) and conversion scripts for JRDB. There is no network code, no weights
and no detections, even though the paper's title presents a network (the detector is DCCLA/ELPTNet by the same
authors). JRDB itself needs a registered account. So the demo generates a synthetic JRDB-like set in exactly the
layout the conversion scripts produce, runs the unmodified `jrdb_3DMOT.py` and `run_jrdb_3d.py`, and checks the
metrics. Everything runs CPU-only in a 550 MB image in about 15 s. Result: **partial**. The released code works
end to end, but the paper's JRDB numbers cannot be reproduced without JRDB and the unreleased detections.

## Repository

- `jrdb_3DMOT.py` + `jrdb.yaml`: tracking over `tracking_seqs` [2, 7, 11, 16, 17, 25, 26] (JRDB val split),
  KF parameters, `post_score` 0.7, output KITTI-tracking text files.
- `tracker/`: KF (constant acceleration on x,y,z plus box size/yaw), greedy centre-distance association (< 2 m,
  weighted by prediction score), trajectory birth/death, per-frame score filtering.
- `dataset/`: KITTI-tracking reader. Only the number of `velodyne/<seq>/*` files matters; detections are read
  from `<det>/<seq>/<frame>.txt`.
- `convertto.py`, `tracking_eval/convert_dataset_to_KITTI_tracking.py`: JRDB detections / GT -> KITTI format.
- `tracking_eval/TrackEval/scripts/run_jrdb_3d.py`: JRDB 3D evaluation (3D IoU, CLEAR threshold 0.3).
- Requirements in README: python>=3.10, PyTorch, CUDA, opencv, easydict, numpy, scipy. PyTorch/CUDA are not
  actually imported anywhere.

## Steps

1. Read README, `jrdb_3DMOT.py`, `tracker/`, `dataset/`, the conversion scripts and `trackeval/datasets/jrdb_3d_box.py`
   to get the exact file formats:
   - detections: `Pedestrian -1 x7 h w l x y z ry score` (KITTI camera frame), turned into LiDAR coordinates
     with the fixed V2C in `KittiTrackingDataset`;
   - GT (`convert_3d`, default `--gt False`): `frame id Pedestrian 0 0 -1 -1 -1 -1 -1 x y z h l w ry 1` with
     x=-cy, y=-cz+h/2, z=cx, ry=-rot_z;
   - tracker output: the same column order (+ score), so GT and results line up in TrackEval;
   - seqmap `evaluate_tracking.seqmap.val` rows `<seq> empty 000000 <nframes>`.
   I found no NN training or inference code, so the repo is not `skipped_nn`.
2. Wrote `docker/demo/make_synthetic_jrdb.py`: 15 pedestrians per sequence (20 % standing, the rest walking
   0.6-1.5 m/s with a heading random walk) in a 24 m x 24 m area around the LiDAR. Detections have 5 cm
   position noise, 3 cm size noise, 0.1 rad yaw noise, 10 % misses and about 1 low-score false positive per
   frame.
3. Wrote `Dockerfile` (python:3.10-slim; numpy 1.23.5 because TrackEval uses `np.bool`) and
   `docker/demo/run_demo.py`. The runner calls both upstream scripts via subprocess, with paths passed through
   a copy of `jrdb.yaml` written to a tempdir and the TrackEval CLI flags `--GT_FOLDER/--TRACKERS_FOLDER`. It
   runs as non-root user `demo`. Builds and runs used `--cpus=3`; pip installs only wheels, so no parallel
   make was involved.
4. First run: the tracking and the evaluation worked. My runner then looked for `pedestrian_summary.txt`, which
   this TrackEval fork does not write, so I now parse the COMBINED rows from stdout. The first synthetic scores
   were U(0.6, 1.0), and `post_score: 0.7` (with `latency: 0`, a per-frame filter) dropped 25 % of the true
   boxes. I changed the scores to N(0.85, 0.1) to look like a confident detector.
5. Sanity check with perfect detections (no noise, misses or false positives): MOTA 92.8 %, HOTA 69.4 %,
   IDF1 78.5 %. The remaining gap comes from the 0.1 rad yaw noise, the score filter and the upstream 3D IoU
   (see the notes below).
6. `pyflakes` reports nothing on the demo scripts. I removed the intermediate images I had built.

## Result

```
[synthetic] 7 seqs x 200 frames: 8649 GT boxes, 7803 true detections, 1385 false positives
Tracking frames:  1400
Tracking FPS: 165.77719720878943
HOTA  COMBINED  HOTA 52.073  DetA 69.747  AssA 38.899  LocA 87.518
CLEAR COMBINED  MOTA 81.501  MOTP 14.617  CLR_Re 84.241  CLR_Pr 98.78  IDSW 147  MT 86  PT 19  ML 0  Frag 1098
Identity COMBINED  IDF1 63.339  IDR 58.677  IDP 68.804
OSPA  COMBINED  0.76185
[demo] tracker FPS (CPU, tracking only): 165.77719720878943
[demo] metrics: MOTA 81.501%  HOTA 52.073%  IDF1 63.339%  OSPA 0.762  IDSW 147  (paper on JRDB test: MOTA 32.653%, OSPA 0.783, IDF1 28.686%, HOTA 25.538%)
[demo] RESULT: PASS
```

The output is deterministic (seed 0); the FPS varies between runs (165-283 FPS).

## How to reproduce

```bash
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/jinzhengguang__ELPTNet.git
cd jinzhengguang__ELPTNet
docker build -t osrr/jinzhengguang__elptnet:demo .
docker run --rm osrr/jinzhengguang__elptnet:demo        # synthetic demo, ~15 s
# with real JRDB (account needed) and your detector's JRDB-format detections, converted as in the README:
docker run --rm -v <data>:/data -e DEMO_DATA=/data -e DEMO_MIN_HOTA=0 -e DEMO_MIN_MOTA=0 osrr/jinzhengguang__elptnet:demo
```

## Limitations / notes

- The paper's numbers are on the JRDB test set (submission server) and use the authors' detections. Neither
  the detector nor its detections are in the repo, and JRDB requires registration. The synthetic metrics only
  show that the tracker and the evaluation pipeline work; they cannot be compared with the paper.
- The paper's "network" is not in the repo. The release is the tracking-by-detection back end and the
  evaluation code, and the README's PyTorch/CUDA requirements are not used.
- Upstream quirks I noticed and left as they are: `_calculate_box_ious_3d` takes the union of the vertical
  extents as "height", and the column it reads as height is a footprint size, which explains the low MOTP
  (14.6) next to a HOTA LocA of 87.5. `save_one_seq` computes `proc_time = s - time.time()` (negative, so the
  reported FPS is slightly too high). `KittiTrackingDataset` uses `len(files) - 1` frames, so the generator
  writes one extra placeholder frame.
- With `latency: 0`, `post_score` filters individual frames, not whole tracks, so the output depends on the
  calibration of the detector scores.
- CPU only; no GPU code path exists.

## Reviewer note (2026-12-16)

Partial stands, and it is a thin partial. The repository has only the tracking back end and the evaluation, with no ELPTNet network, weights or detections. The tracker and the JRDB 3D evaluation were exercised only on synthetic JRDB-format data we generated, so the metrics are our own benchmark's and say nothing about the paper's JRDB test results (MOTA 32.65%, HOTA 25.54%). The upstream evaluation quirks noted above (3D IoU height, negative proc_time) were checked against the code before the PR was prepared.
