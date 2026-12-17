# Detektor Zwierząt

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat&logo=python&logoColor=white)
![CustomTkinter](https://img.shields.io/badge/CustomTkinter-GUI-2da46e?style=flat)
![Ultralytics YOLO](https://img.shields.io/badge/Ultralytics-YOLO%20%2F%20ByteTrack-111F68?style=flat)
![PyTorch](https://img.shields.io/badge/PyTorch-EE4C2C?style=flat&logo=pytorch&logoColor=white)
![OpenCV](https://img.shields.io/badge/OpenCV-5C3EE8?style=flat&logo=opencv&logoColor=white)
![FFmpeg](https://img.shields.io/badge/FFmpeg-007808?style=flat&logo=ffmpeg&logoColor=white)
![Matplotlib](https://img.shields.io/badge/Matplotlib-11557C?style=flat)

Desktop application in Python (CustomTkinter + Ultralytics YOLO) for monitoring bird feeder and wildlife camera footage. It tracks animals across frames, identifies European bird species, extracts clips without empty background, and visualizes visit statistics.

## Features

The interface has three main sections:

1. **Batch Analysis**
   - Queue individual video files or entire folders recursively (`.mp4`, `.avi`, `.mkv`, `.mov`, `.wmv`, `.flv`, `.webm`).
   - Runs YOLO / YOLOE object detection with ByteTrack multi-object tracking (`core/pipeline.py`).
   - Optional European bird species classifier (`gfermoto/birdlense-birds-eu`, downloaded automatically on first use) with a feeder-species filter.
   - Extracts clips containing animals (re-encoded MP4 with audio, fast lossless copy, or annotated video with bounding boxes and species labels), generates thumbnails, and can merge a highlight reel.
   - Saves per-video JSON reports (default: `batch_results/`), skips already-processed unchanged files unless re-analysis is forced, exports results to CSV (UTF-8 with BOM, `;` delimiter), and lists videos with animals or empty background.

2. **Stats & Clips**
   - KPI overview (analyzed videos, total visits, unique species, extracted clips, discarded background percentage).
   - Six views: **Ranking** (visits, presence time, max simultaneous), **Daily** (hourly breakdown 0–23), **Monthly** (daily/monthly trend), **Heatmap** (hour vs species), **Clips & Photos** (thumbnail preview, open in player or file explorer), and **JSON Files** (per-file table).
   - Charts can be exported to PNG or PDF.

3. **Player**
   - Folder browser with filename filter and built-in audio/video playback (`pyvidplayer2`).
   - Quick single-video analysis with annotated clip export.

## Requirements & Installation

Python 3.10+ is required.

```bash
pip install customtkinter ultralytics lap torch opencv-python pillow matplotlib pyvidplayer2 static-ffmpeg huggingface-hub
```

`static-ffmpeg` bundles FFmpeg/FFprobe binaries on Windows, so no separate FFmpeg installation is needed. If a CUDA-capable GPU is available, PyTorch will use it automatically; otherwise the app runs on CPU.

## Models

- Detector weights (`.pt`, e.g. `yolo26n.pt`, `yolo26s.pt`, `yoloe-26n-seg.pt`) are discovered automatically in the project root and `models/`.
- The bird species classifier (`models/birdlense-birds-eu.pt`) is downloaded automatically from Hugging Face the first time species classification is enabled.
- Model weights are ignored by git.

## Usage

```bash
python main.py
```

## Localization

The UI language can be switched at runtime from the sidebar (Polish and English are included, and the selection is saved in `app_settings.json`). To add another language, copy `locales/en.json` to `locales/<code>.json`, update `_meta.code` and `_meta.name`, and translate the values — new locale files are picked up automatically on startup.

## Project Structure

- `main.py` — application entry point
- `core/` — detection/tracking pipeline (`pipeline.py`), bird species classifier (`classifier.py`, `species_catalog.py`), FFmpeg utilities (`video_utils.py`), and JSON/CSV storage & aggregations (`storage.py`)
- `ui/` — CustomTkinter UI (`app.py`, `batch_tab.py`, `analysis_tab.py`, `analysis_views.py`, `player_view.py`, `single_analysis.py`, `theme.py`)
- `i18n.py` — localization manager
- `locales/` — translation files (`pl.json`, `en.json`)
