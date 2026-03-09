# retro_vertical_shmup_doc

로컬 실행형 **레트로 세로 슈팅 다큐/리뷰 자동 편집 MVP**입니다.

- 입력: `input/gameplay/*.mp4`, `input/script/narration.txt`
- 출력: `output/final_3x4.mp4`, `output/subtitles.srt`, `output/scene_map.csv`, `output/chapters.txt`, `output/meta.txt`
- 기본 렌더: `1080x1440`, **60fps**, 3:4, 왜곡 없이 letterbox

## 설치
```bash
cd retro_vertical_shmup_doc
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 실행
```bash
python -m src.main --root .
```

### 단축 명령
```bash
make compile
make smoke
make run
```

## 인터넷 없는 환경에서 실행
네트워크가 막힌 환경에서는 `pip install`이 실패할 수 있습니다.

- 이미 의존성이 설치된 파이썬 환경을 재사용하세요.
- OpenCV는 GUI 없는 서버/CI용 `opencv-python-headless`를 사용합니다.
- `cv2`가 없어도 분석 단계는 **ffprobe 기반 fallback(시간 슬라이싱)**으로 동작합니다.
  - 단, 프레임 기반 점수화/썸네일 정확도는 낮아집니다.

## Smoke test (샘플 입력 없이 검증)
아래 명령은 ffmpeg testsrc로 합성 영상을 생성하고 end-to-end 파이프라인을 1회 실행합니다.

```bash
python -m src.main --root . --smoke-test
```

생성 자산:
- `work/test_assets/gameplay/smoke_*.mp4`
- `work/test_assets/script/narration.txt`

최종 산출물:
- `output/final_3x4.mp4`
- `output/subtitles.srt`
- `output/scene_map.csv`

## 진단 로그
파이프라인 시작 시 자동 출력:
- Python 버전
- ffmpeg 사용 가능 여부
- cv2 import 가능 여부
- 입력 gameplay mp4 개수
- narration.txt 존재 여부

## 문제 해결
### cv2 import 실패
- 증상: 로그에 `cv2 import failed` 경고 출력
- 동작: 분석은 fallback 모드로 계속 진행
- 해결: `pip install opencv-python-headless`

### ffmpeg 미설치
- 증상: render/smoke 단계에서 실패
- 해결:
  - Ubuntu: `sudo apt install ffmpeg`
  - macOS: `brew install ffmpeg`

## 현재 한계 / TODO
- scene_type 분류는 휴리스틱 기반(MVP)이라 의미 정확도 제한
- fallback 분석은 시간 구간 분할 중심이라 품질이 낮음
- 음성(TTS wav/mp3) 정밀 싱크는 후속 구현 예정

## 최근 검증 기록
- `python -m compileall src`
- `python -m src.main --root . --smoke-test`

(환경에 따라 ffmpeg/libass 폰트 설정 차이는 있을 수 있음)
