from __future__ import annotations

import csv
import logging
from collections import Counter, defaultdict
from pathlib import Path

logger = logging.getLogger(__name__)


def detect_section(text: str, mapping_cfg: dict) -> str:
    lowered = text.lower()
    for section, keywords in mapping_cfg["section_keywords"].items():
        if any(k.lower() in lowered for k in keywords):
            return section
    return "gameplay"


def detect_explicit_scene(text: str, mapping_cfg: dict) -> str | None:
    lowered = text.lower()
    for scene_type, keywords in mapping_cfg["explicit_scene_keywords"].items():
        if any(k.lower() in lowered for k in keywords):
            return scene_type
    return None


def map_script_to_scenes(subtitle_entries: list[dict], scene_rows: list[dict], cfg: dict, output_csv: Path) -> list[dict]:
    priorities = cfg["scene_priorities"]
    mapping_cfg = cfg["script_mapping"]

    rows: list[dict] = []
    if not scene_rows:
        for e in subtitle_entries:
            rows.append(
                {
                    "subtitle_index": e["index"],
                    "script_text": e["text"],
                    "source_video": "",
                    "clip_start": 0.0,
                    "clip_end": 0.0,
                    "scene_type": "fallback",
                    "score": 0.0,
                    "timeline_start": e["start"],
                    "timeline_end": e["end"],
                }
            )
    else:
        used = set()
        usage_by_video = Counter()
        pools = defaultdict(list)
        sorted_rows = sorted(scene_rows, key=lambda x: float(x.get("score", 0.0)), reverse=True)
        for r in sorted_rows:
            pools[r["scene_type"]].append(r)

        for e in subtitle_entries:
            section = detect_section(e["source_sentence"], mapping_cfg)
            explicit = detect_explicit_scene(e["source_sentence"], mapping_cfg)
            desired = [explicit] if explicit else priorities.get(section, cfg["scene_types"])

            candidates = []
            for st in desired:
                candidates.extend(pools.get(st, []))
            if not candidates:
                candidates = sorted_rows

            best = None
            best_cost = float("-inf")
            for c in candidates:
                key = (c["source_video"], c["start_time"], c["end_time"])
                if key in used:
                    continue
                penalty = usage_by_video[c["source_video"]] * 3.0
                cost = float(c["score"]) - penalty
                if cost > best_cost:
                    best = c
                    best_cost = cost
            if best is None:
                best = candidates[0]

            key = (best["source_video"], best["start_time"], best["end_time"])
            used.add(key)
            usage_by_video[best["source_video"]] += 1

            rows.append(
                {
                    "subtitle_index": e["index"],
                    "script_text": e["text"],
                    "source_video": best["source_video"],
                    "clip_start": best["start_time"],
                    "clip_end": best["end_time"],
                    "scene_type": best["scene_type"],
                    "score": best["score"],
                    "timeline_start": e["start"],
                    "timeline_end": e["end"],
                }
            )

    output_csv.parent.mkdir(parents=True, exist_ok=True)
    fields = ["subtitle_index", "script_text", "source_video", "clip_start", "clip_end", "scene_type", "score", "timeline_start", "timeline_end"]
    with output_csv.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for row in rows:
            w.writerow(row)
    logger.info("Mapped %d subtitle units to scenes", len(rows))
    return rows
