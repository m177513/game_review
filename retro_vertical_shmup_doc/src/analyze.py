from __future__ import annotations

import csv
import logging
from pathlib import Path

from .utils import ffprobe_duration

logger = logging.getLogger(__name__)


try:
    import cv2  # type: ignore
    import numpy as np

    CV2_AVAILABLE = True
except Exception as exc:  # pragma: no cover
    CV2_AVAILABLE = False
    cv2 = None
    np = None
    CV2_IMPORT_ERROR = str(exc)


def classify_scene(mean_motion: float, edge_density: float, bright_spike: float) -> str:
    if bright_spike > 0.22 and mean_motion > 15:
        return "explosion_cluster"
    if edge_density > 0.16 and mean_motion > 10:
        return "heavy_bullet"
    if mean_motion > 20:
        return "enemy_swarm"
    if mean_motion < 6:
        return "stage_start"
    return "charge_attack"


def fallback_analyze_video(video_path: Path, cfg: dict, work_dir: Path) -> list[dict]:
    duration = ffprobe_duration(video_path)
    if duration <= 0:
        return []

    step = max(cfg["analysis"]["min_scene_len_sec"], 2.0)
    scene_types = cfg["scene_types"]
    rows = []
    t = 0.0
    idx = 0
    while t < duration:
        end_t = min(duration, t + step)
        thumb_path = work_dir / "highlights" / f"{video_path.stem}_fallback_{idx:04d}.jpg"
        rows.append(
            {
                "source_video": str(video_path),
                "start_time": round(t, 3),
                "end_time": round(end_t, 3),
                "scene_type": scene_types[idx % len(scene_types)],
                "score": round(50.0 - idx * 0.01, 3),
                "thumbnail_path": str(thumb_path),
            }
        )
        t = end_t
        idx += 1
    logger.warning("Used fallback analyzer for %s (cv2 unavailable)", video_path.name)
    return rows


def analyze_video(video_path: Path, cfg: dict, work_dir: Path) -> list[dict]:
    if not CV2_AVAILABLE:
        return fallback_analyze_video(video_path, cfg, work_dir)

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        logger.warning("Failed to open video: %s", video_path)
        return []

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    sample_fps = cfg["analysis"]["sample_fps"]
    sample_step = max(1, int(fps / sample_fps))
    frame_diff_threshold = cfg["analysis"]["frame_diff_threshold"]
    min_len = cfg["analysis"]["min_scene_len_sec"]
    max_len = cfg["analysis"]["max_scene_len_sec"]

    prev_gray = None
    scene_start = 0.0
    metrics = []
    scene_candidates = []

    i = 0
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        if i % sample_step != 0:
            i += 1
            continue

        ts = i / fps
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 80, 160)
        motion = float(np.mean(cv2.absdiff(gray, prev_gray))) if prev_gray is not None else 0.0
        edge_density = float(np.mean(edges > 0))
        bright_spike = float(np.mean(gray > 220))
        metrics.append((ts, motion, edge_density, bright_spike, frame.copy()))

        should_cut = (len(metrics) >= 2 and motion > frame_diff_threshold) or (ts - scene_start >= max_len)
        if should_cut and (ts - scene_start) >= min_len:
            chunk = [m for m in metrics if scene_start <= m[0] <= ts]
            if chunk:
                mean_motion = float(np.mean([m[1] for m in chunk]))
                mean_edge = float(np.mean([m[2] for m in chunk]))
                mean_bright = float(np.mean([m[3] for m in chunk]))
                score = (
                    mean_motion * cfg["analysis"]["motion_weight"]
                    + mean_edge * 100 * cfg["analysis"]["edge_density_weight"]
                    + mean_bright * 100 * cfg["analysis"]["brightness_spike_weight"]
                )
                scene_type = classify_scene(mean_motion, mean_edge, mean_bright)
                thumb_idx = min(max(0, int(len(chunk) * cfg["analysis"]["thumbnail_time_ratio"])), len(chunk) - 1)
                thumb_path = work_dir / "highlights" / f"{video_path.stem}_{len(scene_candidates):04d}.jpg"
                thumb_path.parent.mkdir(parents=True, exist_ok=True)
                cv2.imwrite(str(thumb_path), chunk[thumb_idx][4])
                scene_candidates.append(
                    {
                        "source_video": str(video_path),
                        "start_time": round(scene_start, 3),
                        "end_time": round(ts, 3),
                        "scene_type": scene_type,
                        "score": round(score, 3),
                        "thumbnail_path": str(thumb_path),
                    }
                )
            scene_start = ts
            metrics = []

        prev_gray = gray
        i += 1

    cap.release()
    return scene_candidates


def analyze_all_videos(input_dir: Path, work_dir: Path, output_scene_csv: Path, cfg: dict) -> list[dict]:
    videos = sorted(input_dir.glob("*.mp4"))
    if not CV2_AVAILABLE:
        logger.warning("cv2 import failed: %s", globals().get("CV2_IMPORT_ERROR", "unknown"))
        logger.warning("OpenCV analysis disabled. Falling back to ffprobe time-slicing heuristic.")

    all_rows: list[dict] = []
    for v in videos:
        all_rows.extend(analyze_video(v, cfg, work_dir))

    output_scene_csv.parent.mkdir(parents=True, exist_ok=True)
    fields = ["source_video", "start_time", "end_time", "scene_type", "score", "thumbnail_path"]
    with output_scene_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for row in all_rows:
            w.writerow(row)
    return all_rows
