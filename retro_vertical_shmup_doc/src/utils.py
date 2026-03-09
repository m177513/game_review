from __future__ import annotations

import json
import logging
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

try:
    import yaml  # type: ignore
    YAML_AVAILABLE = True
except Exception:
    yaml = None
    YAML_AVAILABLE = False


def setup_logging(level: str = "INFO") -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )


def ensure_dirs(paths: list[Path]) -> None:
    for p in paths:
        p.mkdir(parents=True, exist_ok=True)


def default_config() -> dict[str, Any]:
    return {
        "project": {"name": "retro_vertical_shmup_doc", "preferred_profile": "vertical_3x4"},
        "render": {
            "profiles": {"vertical_3x4": {"width": 1080, "height": 1440, "fps": 60, "background_color": "black", "pixel_format": "yuv420p"}},
            "preserve_aspect": True,
            "avoid_crop": True,
            "fit_mode": "letterbox",
        },
        "subtitles": {"max_lines": 2, "max_chars_per_line": 20, "min_duration_sec": 1.3, "max_duration_sec": 6.0, "chars_per_second": 7.5},
        "analysis": {
            "sample_fps": 2,
            "min_scene_len_sec": 1.2,
            "max_scene_len_sec": 8.0,
            "frame_diff_threshold": 18.0,
            "motion_weight": 0.45,
            "edge_density_weight": 0.25,
            "brightness_spike_weight": 0.30,
            "thumbnail_time_ratio": 0.5,
        },
        "scene_types": ["title_screen", "attract_demo", "stage_start", "enemy_swarm", "heavy_bullet", "explosion_cluster", "charge_attack", "boss_intro", "boss_fight", "stage_clear", "game_over"],
        "scene_priorities": {
            "intro": ["title_screen", "attract_demo", "stage_start"],
            "gameplay": ["enemy_swarm", "charge_attack", "heavy_bullet", "explosion_cluster"],
            "difficulty": ["heavy_bullet", "enemy_swarm", "boss_fight"],
            "ending": ["stage_clear", "game_over", "boss_fight"],
        },
        "script_mapping": {
            "section_keywords": {
                "intro": ["인트로", "도입", "시작", "타이틀", "아케이드"],
                "gameplay": ["게임성", "기체", "차지", "공격", "스테이지", "밸런스"],
                "difficulty": ["난이도", "탄막", "위기", "어렵", "회피", "패턴"],
                "ending": ["결론", "총평", "마무리", "엔딩", "추천", "클리어"],
            },
            "explicit_scene_keywords": {
                "boss_intro": ["보스 등장", "보스 진입"],
                "boss_fight": ["보스전", "보스 패턴"],
                "game_over": ["게임오버"],
                "stage_clear": ["스테이지 클리어", "클리어"],
            },
        },
        "meta": {
            "youtube_title_templates": [
                "[레트로 슈팅 다큐] {game}: 탄막과 밸런스를 다시 보다",
                "{game} 리뷰: 아케이드 감성과 난이도 분석",
                "{game} 플레이 분석 | 보스전, 탄막, 기체 운용 핵심",
            ]
        },
    }


def load_yaml(path: Path) -> dict[str, Any]:
    if YAML_AVAILABLE:
        with path.open("r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    logging.getLogger(__name__).warning("pyyaml unavailable, using built-in default config fallback")
    return default_config()


def save_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def sec_to_srt_time(seconds: float) -> str:
    ms = int(max(0, round(seconds * 1000)))
    h = ms // 3_600_000
    ms %= 3_600_000
    m = ms // 60_000
    ms %= 60_000
    s = ms // 1000
    ms %= 1000
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def sec_to_chapter(seconds: float) -> str:
    s = int(max(0, seconds))
    h = s // 3600
    s %= 3600
    m = s // 60
    s %= 60
    if h:
        return f"{h:02d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


def command_exists(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def ffmpeg_available() -> bool:
    return command_exists("ffmpeg")


def ffprobe_duration(path: Path) -> float:
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    try:
        out = subprocess.check_output(cmd, text=True).strip()
        return float(out)
    except Exception:
        return 0.0


def log_environment(logger: logging.Logger, gameplay_count: int, narration_exists: bool, cv2_ready: bool) -> None:
    logger.info("Python version: %s", sys.version.split()[0])
    logger.info("ffmpeg available: %s", ffmpeg_available())
    logger.info("cv2 available: %s", cv2_ready)
    logger.info("input gameplay mp4 count: %d", gameplay_count)
    logger.info("narration.txt exists: %s", narration_exists)
