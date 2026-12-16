# ELPTNet (IROS 2025) - LiDAR 3D pedestrian tracking (Kalman-filter tracker + JRDB TrackEval), CPU only.
#
# Build:  docker build -t osrr/jinzhengguang__elptnet:demo .
# Demo:   docker run --rm osrr/jinzhengguang__elptnet:demo
#         Generates 7 synthetic JRDB-like sequences (ids 2 7 11 16 17 25 26 as in jrdb.yaml) of walking
#         pedestrians with noisy detections, runs jrdb_3DMOT.py, evaluates with the bundled JRDB 3D TrackEval
#         (HOTA / CLEAR / Identity / OSPA) and prints "[demo] RESULT: PASS|FAIL".
#         Env: DEMO_FRAMES [200], DEMO_PEOPLE [15], DEMO_SEED [0], DEMO_OUT [tempdir], DEMO_MIN_HOTA [50],
#         DEMO_MIN_MOTA [50].
# Real JRDB (needs a JRDB account + DCCLA/ELPTNet detections in JRDB KITTI submission format): convert them
#         with tracking_eval/convert_dataset_to_KITTI_tracking.py and convertto.py (README), then
#         docker run --rm -v <data>:/data -e DEMO_DATA=/data osrr/jinzhengguang__elptnet:demo
#         where <data> holds trackerjrdb19/ and detections/ (add -e DEMO_MIN_HOTA=0 -e DEMO_MIN_MOTA=0: the
#         PASS thresholds are meant for the synthetic set; the paper's numbers are on the JRDB test server).
FROM python:3.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 MPLBACKEND=Agg
# np.bool is used by the bundled TrackEval -> numpy < 1.24
RUN pip install numpy==1.23.5 scipy==1.10.1 opencv-python-headless==4.8.1.78 easydict==1.11 \
        tqdm==4.66.4 PyYAML==6.0.1 matplotlib==3.7.5 pycocotools==2.0.7

WORKDIR /opt/ELPTNet
COPY . /opt/ELPTNet

RUN useradd -m -u 1000 demo
USER demo
ENV ELPTNET_ROOT=/opt/ELPTNet
CMD ["python", "docker/demo/run_demo.py"]
