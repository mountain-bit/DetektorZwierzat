# Detektor Zwierząt

Desktop application written in Python (Tkinter + Ultralytics YOLO) for browsing video recordings, detecting objects/animals (e.g. birds from trail cameras), and analyzing detection statistics.

## Features

The application is split into three tabs:

1. **Video Player**
   - Browse a folder of video files (`.mp4`, `.avi`, `.mkv`, `.mov`, `.wmv`, `.flv`, `.webm`).
   - Built-in player with audio (Play, Pause, Stop) and file modification timestamp display.
   - Single-video YOLO detection (`Info` button) using the selected model — saves the annotated video to `detect/analiza/` and lists detected classes.

2. **Batch Processing**
   - Run YOLO inference across multiple videos at once (`conf=0.5`, ignoring the `bench` class).
   - Saves per-video results as JSON files (default directory: `batch_results/`). Videos already processed with the same model and unmodified since the last run are skipped automatically.
   - Tracks progress, elapsed time, average time per file, and estimated completion time.
   - Aggregates selected JSON files into a single CSV report (`utf-8-sig`, `;` delimiter — ready for Excel).
   - Generates bar charts from JSON files or a CSV report, and lists videos with no detections or without `bird` detections.

3. **Results Analysis**
   - Inspect individual JSON result files in a table (class, occurrence count, average and max confidence).
   - Daily activity view with an hourly stacked bar chart (0–23), filterable by date and model.
   - Monthly view (planned).

## Requirements & Installation

Python 3.10+ (with `tkinter`) is required.

```bash
pip install ultralytics pyvidplayer2 static-ffmpeg pillow matplotlib
```

`static-ffmpeg` bundles FFmpeg/FFprobe binaries on Windows, so no separate FFmpeg installation is needed.

## YOLO Models

Place `.pt` or `.yaml` model files in the project root directory. The app detects them automatically and lists them in the model dropdown. Model weights are not tracked in git.

## Usage

```bash
python video_list.py
```

## Project Structure

- `video_list.py` — application entry point and video player tab
- `button_handlers.py` — single-video YOLO detection handler
- `batch_tab.py` — batch processing, CSV export, summary charts, and result filtering
- `analysis_tab.py` — JSON results browser and daily activity charts
- `i18n.py` — localization manager
- `locales/` — UI translation files (`pl.json`, `en.json`)

## Localization

The interface language can be switched at runtime from the top bar (Polish and English are included, and the selection is saved locally). To add another language, copy `locales/en.json` to `locales/<code>.json`, update `_meta.code` and `_meta.name`, and translate the values — the app loads new locale files automatically.
