"""Headless ELPTNet tracking demo: synthetic JRDB-like data -> jrdb_3DMOT.py -> TrackEval JRDB 3D metrics.

Env: DEMO_OUT (output dir, default: a new tempfile directory), DEMO_FRAMES [200], DEMO_PEOPLE [15],
DEMO_SEED [0], DEMO_MIN_HOTA [50], DEMO_MIN_MOTA [50]. Set DEMO_DATA to a directory that already holds
real converted JRDB data (trackerjrdb19/ + detections/) to skip the synthetic generator.
"""
import os
import subprocess
import sys
import tempfile

import yaml

REPO = os.environ.get("ELPTNET_ROOT", os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
HERE = os.path.dirname(os.path.abspath(__file__))


def run(cmd, cwd=REPO):
    print("[demo] $ " + " ".join(cmd), flush=True)
    proc = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False)
    print(proc.stdout, flush=True)
    if proc.returncode != 0:
        print("[demo] command failed with code %d" % proc.returncode)
        print("[demo] RESULT: FAIL")
        sys.exit(1)
    return proc.stdout


def parse_combined(log):
    """Collect the COMBINED row of every TrackEval metric table printed on stdout."""
    metrics, header = {}, None
    for line in log.splitlines():
        cols = line.split()
        if len(cols) > 2 and cols[0].endswith(":") and cols[1].endswith("-pedestrian"):
            header = cols[2:]
        elif cols and cols[0] == "COMBINED" and header:
            metrics.update(zip(header, (float(v) for v in cols[1:])))
            header = None
    return metrics


def main():
    out = os.environ.get("DEMO_OUT") or tempfile.mkdtemp(prefix="elptnet_demo_")
    os.makedirs(out, exist_ok=True)
    data = os.environ.get("DEMO_DATA")
    if not data:
        data = os.path.join(out, "data")
        run([sys.executable, os.path.join(HERE, "make_synthetic_jrdb.py"), "--out", data,
             "--frames", os.environ.get("DEMO_FRAMES", "200"),
             "--people", os.environ.get("DEMO_PEOPLE", "15"),
             "--seed", os.environ.get("DEMO_SEED", "0")])

    with open(os.path.join(REPO, "jrdb.yaml")) as f:
        cfg = yaml.safe_load(f)
    cfg["dataset_path"] = os.path.join(data, "trackerjrdb19", "sequences")
    cfg["detections_path"] = os.path.join(data, "detections")
    trackers = os.path.join(out, "dt")
    cfg["save_path"] = os.path.join(trackers, "ELPTNet", "data")
    cfg_file = os.path.join(out, "jrdb_demo.yaml")
    with open(cfg_file, "w") as f:
        yaml.safe_dump(cfg, f)

    track_log = run([sys.executable, "jrdb_3DMOT.py", "--cfg_file", cfg_file])
    eval_log = run([sys.executable, "tracking_eval/TrackEval/scripts/run_jrdb_3d.py",
         "--GT_FOLDER", os.path.join(data, "trackerjrdb19"), "--TRACKERS_FOLDER", trackers,
         "--USE_PARALLEL", "False", "--PLOT_CURVES", "False"])

    m = parse_combined(eval_log)
    fps = [line.split(":")[1].strip() for line in track_log.splitlines() if line.startswith("Tracking FPS")]
    print("[demo] tracker FPS (CPU, tracking only): %s" % (fps[0] if fps else "?"))
    print("[demo] metrics: MOTA %.3f%%  HOTA %.3f%%  IDF1 %.3f%%  OSPA %.3f  IDSW %d  (paper on JRDB test: "
          "MOTA 32.653%%, OSPA 0.783, IDF1 28.686%%, HOTA 25.538%%)"
          % (m["MOTA"], m["HOTA"], m["IDF1"], m.get("OSPA", float("nan")), int(m.get("IDSW", -1))))
    print("[demo] results in %s" % trackers)
    ok = m["HOTA"] >= float(os.environ.get("DEMO_MIN_HOTA", "50")) and \
        m["MOTA"] >= float(os.environ.get("DEMO_MIN_MOTA", "50"))
    print("[demo] RESULT: %s" % ("PASS" if ok else "FAIL"))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
