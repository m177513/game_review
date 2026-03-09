from __future__ import annotations

import argparse
import logging
import subprocess
from pathlib import Path

from .analyze import CV2_AVAILABLE, analyze_all_videos
from .mapper import map_script_to_scenes
from .render import render
from .subtitles import build_subtitles
from .utils import (
    command_exists,
    ensure_dirs,
    ffmpeg_available,
    load_yaml,
    log_environment,
    sec_to_chapter,
    setup_logging,
)

logger = logging.getLogger(__name__)


def write_chapters(subs: list[dict], out_path: Path) -> None:
    total = len(subs)
    idxs = [0, max(1, total // 3), max(2, (2 * total) // 3)]
    labels = ["Intro", "Gameplay Analysis", "Difficulty & Conclusion"]
    lines = []
    for i, label in zip(idxs, labels):
        ts = sec_to_chapter(subs[min(i, total - 1)]["start"]) if subs else "00:00"
        lines.append(f"{ts} {label}")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def write_meta(script_path: Path, out_path: Path, cfg: dict) -> None:
    game = script_path.stem.replace("_", " ") or "Strikers 1945"
    titles = [t.format(game=game) for t in cfg["meta"]["youtube_title_templates"]]
    desc = (
        "이 영상은 레트로 세로형 슈팅 게임 플레이를 기반으로 게임성, 난이도, 보스전 구성을 정리한 리뷰 다큐입니다.\n"
        "자동 장면 추출/매핑 파이프라인으로 제작되었으며, 후속 버전에서 실제 TTS 싱크를 지원합니다."
    )
    pinned = "가장 인상 깊었던 보스 패턴과 기체를 댓글로 남겨주세요!"
    out_path.write_text(
        "\n".join(["[YouTube Titles]"] + titles + ["", "[Description]", desc, "", "[Pinned Comment]", pinned]),
        encoding="utf-8",
    )


def run_ffmpeg(cmd: list[str]) -> None:
    logger.info("RUN: %s", " ".join(cmd))
    subprocess.run(cmd, check=True)


def create_smoke_assets(root: Path, fps: int) -> None:
    gameplay_dir = root / "work/test_assets/gameplay"
    script_dir = root / "work/test_assets/script"
    ensure_dirs([gameplay_dir, script_dir])

    narration = script_dir / "narration.txt"
    narration.write_text(
        "인트로에서 타이틀과 분위기를 빠르게 소개합니다.\n"
        "중반에는 일반 전투와 차지 공격 운용을 설명합니다.\n"
        "후반에는 탄막 밀집 구간과 보스전을 요약합니다.\n"
        "마지막으로 총평과 추천 포인트를 정리합니다.\n",
        encoding="utf-8",
    )

    ensure_dirs([root / "input/gameplay", root / "input/script"])
    (root / "input/script/narration.txt").write_text(narration.read_text(encoding="utf-8"), encoding="utf-8")

    if not ffmpeg_available():
        logger.warning("ffmpeg not found: smoke-test will run in no-video fallback mode")
        return

    templates = ["testsrc2", "smptebars", "testsrc"]
    for idx, src in enumerate(templates, start=1):
        out = gameplay_dir / f"smoke_{idx}.mp4"
        vf = f"{src}=size=720x960:rate={fps}:duration=6"
        run_ffmpeg(["ffmpeg", "-y", "-f", "lavfi", "-i", vf, "-pix_fmt", "yuv420p", str(out)])
        (root / "input/gameplay" / out.name).write_bytes(out.read_bytes())


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Retro vertical shmup documentary pipeline")
    p.add_argument("--root", type=Path, default=Path("."), help="project root")
    p.add_argument("--config", type=Path, default=Path("config/rules.yaml"))
    p.add_argument("--skip-render", action="store_true")
    p.add_argument("--smoke-test", action="store_true", help="create synthetic assets and run full pipeline")
    p.add_argument("--log-level", default="INFO")
    return p.parse_args()


def main() -> None:
    args = parse_args()
    root = args.root.resolve()
    setup_logging(args.log_level)

    ensure_dirs(
        [
            root / "input/gameplay",
            root / "input/script",
            root / "work/frames",
            root / "work/scenes",
            root / "work/highlights",
            root / "work/subtitles",
            root / "work/tts",
            root / "output",
        ]
    )

    cfg = load_yaml((root / args.config).resolve() if not args.config.is_absolute() else args.config)

    if args.smoke_test:
        create_smoke_assets(root, cfg["render"]["profiles"][cfg["project"]["preferred_profile"]]["fps"])

    script_path = root / "input/script/narration.txt"
    gameplay_count = len(list((root / "input/gameplay").glob("*.mp4")))
    log_environment(logger, gameplay_count, script_path.exists(), CV2_AVAILABLE)

    if not script_path.exists():
        raise FileNotFoundError(f"Missing narration script: {script_path}")

    if gameplay_count == 0 and not args.smoke_test:
        raise FileNotFoundError("No gameplay mp4 found under input/gameplay")

    try:
        subtitles_path = root / "output/subtitles.srt"
        subtitle_entries = build_subtitles(script_path, root / "work", subtitles_path, cfg)

        if gameplay_count > 0 and command_exists("ffprobe"):
            scene_candidates_csv = root / "work/scenes/scene_candidates.csv"
            scene_df = analyze_all_videos(root / "input/gameplay", root / "work", scene_candidates_csv, cfg)
        else:
            logger.warning("Skipping video analysis (no gameplay or ffprobe unavailable). Using fallback scene rows.")
            scene_df = []

        scene_map_csv = root / "output/scene_map.csv"
        map_script_to_scenes(subtitle_entries, scene_df, cfg, scene_map_csv)

        write_chapters(subtitle_entries, root / "output/chapters.txt")
        write_meta(script_path, root / "output/meta.txt", cfg)

        if not args.skip_render:
            if not ffmpeg_available() or gameplay_count == 0:
                logger.warning("Skipping render: ffmpeg missing or no gameplay input. final_3x4.mp4 will not be produced.")
            else:
                render(scene_map_csv, subtitles_path, root / "output/final_3x4.mp4", root / "work", cfg)

    except Exception as exc:
        logger.error("Pipeline failed: %s", exc)
        logger.error("Tip: run --smoke-test for synthetic inputs, install ffmpeg, and install requirements.")
        raise

    logger.info("Pipeline completed")


if __name__ == "__main__":
    main()
