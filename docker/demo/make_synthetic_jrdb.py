"""Generate a small synthetic JRDB-like 3D pedestrian tracking set in the layout ELPTNet expects.

The real JRDB data (and the ELPTNet/DCCLA detections) need a JRDB account, so this script
simulates walking pedestrians around a 360-degree LiDAR and writes:

  <out>/trackerjrdb19/sequences/velodyne/<seq>/<frame>.bin   (empty placeholders, only counted)
  <out>/trackerjrdb19/label_02/<seq>.txt                     (ground truth, as convert_dataset_to_KITTI_tracking.py)
  <out>/trackerjrdb19/evaluate_tracking.seqmap.val           (sequence list for TrackEval)
  <out>/detections/<seq>/<frame>.txt                         (noisy detections, as convertto.py)

Detections have position/size/yaw noise, missed detections and low-score false positives.
"""
import argparse
import os

import numpy as np


def wrap_rot_y(rot_z):
    """JRDB rot_z -> KITTI rotation_y, as in convert_dataset_to_KITTI_tracking.convert_3d."""
    rot_z = np.mod(rot_z, 2 * np.pi)
    return -rot_z if rot_z < np.pi else 2 * np.pi - rot_z


def lidar_to_kitti_cam(cx, cy, cz, h):
    """Box centre in the JRDB LiDAR frame -> KITTI camera bottom-centre (x, y, z)."""
    return -cy, -cz + h / 2.0, cx


def simulate_sequence(rng, n_frames, n_people, area, dt):
    people = []
    for pid in range(n_people):
        start = int(rng.integers(0, max(1, n_frames - 30)))
        length = int(rng.integers(40, n_frames + 1))
        end = min(n_frames, start + length)
        pos = rng.uniform(-area, area, size=2)
        heading = rng.uniform(0, 2 * np.pi)
        speed = 0.0 if rng.random() < 0.2 else rng.uniform(0.6, 1.5)
        size = (rng.uniform(1.5, 1.9), rng.uniform(0.5, 0.7), rng.uniform(0.4, 0.6))  # h, w, l
        states = {}
        for t in range(start, end):
            heading += rng.normal(0.0, 0.05)
            pos = pos + speed * dt * np.array([np.cos(heading), np.sin(heading)])
            states[t] = (pos[0], pos[1], heading)
        people.append((pid + 1, size, states))
    return people


def write_sequence(rng, seq_root, det_root, gt_dir, seq_id, people, n_frames, args):
    name = "%04d" % seq_id
    velo_dir = os.path.join(seq_root, "velodyne", name)
    det_dir = os.path.join(det_root, name)
    os.makedirs(velo_dir, exist_ok=True)
    os.makedirs(det_dir, exist_ok=True)
    # KittiTrackingDataset uses len(files) - 1 frames, so write one extra placeholder
    for t in range(n_frames + 1):
        open(os.path.join(velo_dir, "%06d.bin" % t), "wb").close()

    gt_lines = []
    n_gt = n_det = n_fp = 0
    ground = -1.0  # JRDB LiDAR sits about 1 m above the floor
    for t in range(n_frames):
        det_lines = []
        for pid, (h, w, l), states in people:
            if t not in states:
                continue
            cx, cy, rot_z = states[t]
            cz = ground + h / 2.0
            x, y, z = lidar_to_kitti_cam(cx, cy, cz, h)
            gt_lines.append("%d %d Pedestrian 0 0 -1 -1 -1 -1 -1 %.6f %.6f %.6f %.6f %.6f %.6f %.6f 1\n"
                            % (t, pid, x, y, z, h, l, w, wrap_rot_y(rot_z)))
            n_gt += 1
            if rng.random() < args.miss_rate:
                continue
            nx, ny = rng.normal(0.0, args.pos_noise, size=2)
            dh, dw, dl = rng.normal(0.0, args.size_noise, size=3)
            dx, dy, dz = lidar_to_kitti_cam(cx + nx, cy + ny, cz, h + dh)
            ry = wrap_rot_y(rot_z + rng.normal(0.0, 0.1))
            score = float(np.clip(rng.normal(0.85, 0.1), 0.3, 1.0))
            det_lines.append("Pedestrian -1 -1 -1 -1 -1 -1 -1 %.6f %.6f %.6f %.6f %.6f %.6f %.6f %.6f"
                             % (h + dh, w + dw, l + dl, dx, dy, dz, ry, score))
            n_det += 1
        for _ in range(rng.poisson(args.fp_rate)):
            cx, cy = rng.uniform(-args.area, args.area, size=2)
            h = rng.uniform(1.4, 1.9)
            x, y, z = lidar_to_kitti_cam(cx, cy, ground + h / 2.0, h)
            det_lines.append("Pedestrian -1 -1 -1 -1 -1 -1 -1 %.6f %.6f %.6f %.6f %.6f %.6f %.6f %.6f"
                             % (h, 0.6, 0.5, x, y, z, rng.uniform(-np.pi, np.pi), rng.uniform(0.1, 0.75)))
            n_fp += 1
        with open(os.path.join(det_dir, "%06d.txt" % t), "w") as f:
            f.write("\n".join(det_lines))
    with open(os.path.join(gt_dir, name + ".txt"), "w") as f:
        f.writelines(gt_lines)
    return n_gt, n_det, n_fp


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", required=True)
    parser.add_argument("--seqs", type=int, nargs="+", default=[2, 7, 11, 16, 17, 25, 26])
    parser.add_argument("--frames", type=int, default=200)
    parser.add_argument("--people", type=int, default=15)
    parser.add_argument("--area", type=float, default=12.0)
    parser.add_argument("--pos_noise", type=float, default=0.05)
    parser.add_argument("--size_noise", type=float, default=0.03)
    parser.add_argument("--miss_rate", type=float, default=0.1)
    parser.add_argument("--fp_rate", type=float, default=1.0)
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    rng = np.random.default_rng(args.seed)
    gt_root = os.path.join(args.out, "trackerjrdb19")
    seq_root = os.path.join(gt_root, "sequences")
    gt_dir = os.path.join(gt_root, "label_02")
    det_root = os.path.join(args.out, "detections")
    os.makedirs(gt_dir, exist_ok=True)
    seqmap = []
    totals = np.zeros(3, int)
    for seq in args.seqs:
        people = simulate_sequence(rng, args.frames, args.people, args.area, 0.1)
        totals += write_sequence(rng, seq_root, det_root, gt_dir, seq, people, args.frames, args)
        seqmap.append("%04d empty 000000 %06d\n" % (seq, args.frames))
    with open(os.path.join(gt_root, "evaluate_tracking.seqmap.val"), "w") as f:
        f.writelines(seqmap)
    print("[synthetic] %d seqs x %d frames: %d GT boxes, %d true detections, %d false positives"
          % (len(args.seqs), args.frames, totals[0], totals[1], totals[2]))


if __name__ == "__main__":
    main()
