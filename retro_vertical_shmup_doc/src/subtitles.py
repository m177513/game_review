from __future__ import annotations

import logging
import re
from pathlib import Path

from .utils import sec_to_srt_time

logger = logging.getLogger(__name__)


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?。！？])\s+|\n+", text)
    return [p.strip() for p in parts if p.strip()]


def wrap_line(text: str, max_chars: int) -> list[str]:
    words = text.split(" ")
    if len(words) == 1 and len(text) <= max_chars:
        return [text]
    lines: list[str] = []
    current = ""
    for word in words:
        trial = word if not current else f"{current} {word}"
        if len(trial) <= max_chars:
            current = trial
        else:
            if current:
                lines.append(current)
                current = word
            else:
                lines.append(word[:max_chars])
                current = word[max_chars:]
    if current:
        lines.append(current)
    return lines


def subtitle_chunks(sent: str, max_lines: int, max_chars: int) -> list[str]:
    lines = wrap_line(sent, max_chars)
    chunks = []
    for i in range(0, len(lines), max_lines):
        chunks.append("\n".join(lines[i : i + max_lines]))
    return chunks


def estimate_duration(text: str, cps: float, min_sec: float, max_sec: float) -> float:
    dur = len(text.replace("\n", "")) / max(cps, 0.1)
    return max(min_sec, min(max_sec, dur))


def build_subtitles(script_path: Path, work_dir: Path, output_srt: Path, cfg: dict) -> list[dict]:
    src = script_path.read_text(encoding="utf-8")
    sentences = split_sentences(src)
    sub_cfg = cfg["subtitles"]

    entries: list[dict] = []
    t = 0.0
    idx = 1
    for s in sentences:
        for chunk in subtitle_chunks(s, sub_cfg["max_lines"], sub_cfg["max_chars_per_line"]):
            dur = estimate_duration(
                chunk,
                sub_cfg["chars_per_second"],
                sub_cfg["min_duration_sec"],
                sub_cfg["max_duration_sec"],
            )
            entries.append(
                {
                    "index": idx,
                    "start": t,
                    "end": t + dur,
                    "text": chunk,
                    "source_sentence": s,
                }
            )
            t += dur
            idx += 1

    output_srt.parent.mkdir(parents=True, exist_ok=True)
    with output_srt.open("w", encoding="utf-8") as f:
        for e in entries:
            f.write(f"{e['index']}\n")
            f.write(f"{sec_to_srt_time(e['start'])} --> {sec_to_srt_time(e['end'])}\n")
            f.write(f"{e['text']}\n\n")

    tts_path = work_dir / "tts" / "narration_tts.txt"
    tts_path.parent.mkdir(parents=True, exist_ok=True)
    tts_path.write_text("\n".join([e["source_sentence"] for e in entries]), encoding="utf-8")

    logger.info("Generated %d subtitle entries", len(entries))
    return entries
