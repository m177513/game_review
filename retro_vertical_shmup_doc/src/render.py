from __future__ import annotations

import csv
import json
import logging
import shlex
import subprocess
from pathlib import Path

from .layout import fit_into_canvas

logger = logging.getLogger(__name__)


def probe_resolution(video_path: Path) -> tuple[int, int]:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height",
        "-of",
        "json",
        str(video_path),
    ]
    try:
        data = json.loads(subprocess.check_output(cmd, text=True))
        stream = data.get("streams", [{}])[0]
        return int(stream.get("width", 1080)), int(stream.get("height", 1440))
    except Exception:
        return 1080, 1440


def run(cmd: list[str]) -> None:
    logger.info("RUN: %s", " ".join(shlex.quote(c) for c in cmd))
    subprocess.run(cmd, check=True)


def render(scene_map_csv: Path, srt_path: Path, output_path: Path, work_dir: Path, cfg: dict) -> None:
    with scene_map_csv.open("r", encoding="utf-8") as f:
        df = list(csv.DictReader(f))
    if not df:
        raise RuntimeError("scene_map.csv is empty; cannot render")

    profile = cfg["render"]["profiles"][cfg["project"]["preferred_profile"]]
    canvas_w, canvas_h = profile["width"], profile["height"]

    clips_dir = work_dir / "scenes"
    clips_dir.mkdir(parents=True, exist_ok=True)
    concat_list = work_dir / "scenes" / "concat.txt"

    clip_paths = []
    for idx, row in enumerate(df):
        src = Path(row["source_video"])
        if not src.exists():
            continue
        out_clip = clips_dir / f"clip_{idx:04d}.mp4"

        duration = max(0.5, float(row["timeline_end"]) - float(row["timeline_start"]))
        src_w, src_h = probe_resolution(src)
        out_w, out_h, x, y = fit_into_canvas(src_w, src_h, canvas_w, canvas_h)
        vf = f"scale={out_w}:{out_h},pad={canvas_w}:{canvas_h}:{x}:{y}:black,fps={profile['fps']}"

        run(
            [
                "ffmpeg",
                "-y",
                "-ss",
                str(row["clip_start"]),
                "-to",
                str(row["clip_end"]),
                "-i",
                str(src),
                "-t",
                str(duration),
                "-an",
                "-vf",
                vf,
                "-c:v",
                "libx264",
                "-pix_fmt",
                profile["pixel_format"],
                str(out_clip),
            ]
        )
        clip_paths.append(out_clip)

    if not clip_paths:
        raise RuntimeError("No renderable clips found in scene_map.csv")

    with concat_list.open("w", encoding="utf-8") as f:
        for p in clip_paths:
            f.write(f"file '{p.resolve()}'\n")

    joined = work_dir / "scenes" / "joined.mp4"
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(joined)])

    escaped_srt = str(srt_path).replace(":", "\\:")
    subtitle_filter = f"subtitles={escaped_srt}"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(joined),
            "-vf",
            subtitle_filter,
            "-c:v",
            "libx264",
            "-pix_fmt",
            profile["pixel_format"],
            str(output_path),
        ]
    )
