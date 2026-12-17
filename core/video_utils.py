import json
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import cv2
from static_ffmpeg import add_paths

add_paths()

_PL_TRANSLIT = str.maketrans({
    "ą": "a", "ć": "c", "ę": "e", "ł": "l", "ń": "n", "ó": "o", "ś": "s", "ź": "z", "ż": "z",
    "Ą": "A", "Ć": "C", "Ę": "E", "Ł": "L", "Ń": "N", "Ó": "O", "Ś": "S", "Ź": "Z", "Ż": "Z",
})


def _subprocess_kwargs() -> dict:
    kwargs = {"stdout": subprocess.PIPE, "stderr": subprocess.PIPE}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    return kwargs


def _ffmpeg_bin() -> str:
    add_paths()
    return shutil.which("ffmpeg") or "ffmpeg"


def _ffprobe_bin() -> str:
    add_paths()
    return shutil.which("ffprobe") or "ffprobe"


def slugify_filename(text: str, max_len: int = 40) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", text.translate(_PL_TRANSLIT).lower()).strip("-")
    return (cleaned or "zwierze")[:max_len].strip("-")


def _parse_iso_datetime(value: str) -> Optional[datetime]:
    if not value:
        return None
    val = value.strip()
    if val.endswith("Z"):
        val = val[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(val)
        return dt.astimezone().replace(tzinfo=None) if dt.tzinfo else dt
    except Exception:
        pass
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S", "%Y/%m/%d %H:%M:%S"):
        try:
            return datetime.strptime(val[:19], fmt)
        except Exception:
            continue
    return None


def probe_video_metadata(video_path: str) -> Dict:
    mtime = os.path.getmtime(video_path) if os.path.exists(video_path) else datetime.now().timestamp()
    recorded_dt = datetime.fromtimestamp(mtime)
    duration_sec, fps, width, height = 0.0, 0.0, 0, 0

    try:
        cmd = [
            _ffprobe_bin(), "-v", "quiet", "-print_format", "json",
            "-show_format", "-show_streams", video_path,
        ]
        proc = subprocess.run(cmd, timeout=15, **_subprocess_kwargs())
        if proc.returncode == 0 and proc.stdout:
            info = json.loads(proc.stdout.decode("utf-8", errors="ignore"))
            fmt = info.get("format") or {}
            if fmt.get("duration"):
                duration_sec = float(fmt["duration"])

            tags = fmt.get("tags") or {}
            creation_raw = tags.get("creation_time") or tags.get("com.apple.quicktime.creationdate")
            parsed = _parse_iso_datetime(creation_raw) if creation_raw else None
            if parsed:
                recorded_dt = parsed

            for stream in info.get("streams", []):
                if stream.get("codec_type") != "video":
                    continue
                width = int(stream.get("width") or 0)
                height = int(stream.get("height") or 0)
                rate = stream.get("avg_frame_rate") or stream.get("r_frame_rate") or "0/1"
                if "/" in rate:
                    num, den = rate.split("/", 1)
                    if float(den) > 0:
                        fps = float(num) / float(den)
                if not duration_sec and stream.get("duration"):
                    duration_sec = float(stream["duration"])
                if not parsed:
                    s_tags = stream.get("tags") or {}
                    s_parsed = _parse_iso_datetime(s_tags.get("creation_time", ""))
                    if s_parsed:
                        recorded_dt = s_parsed
                break
    except Exception:
        pass

    if fps <= 0 or duration_sec <= 0 or width <= 0:
        cap = cv2.VideoCapture(video_path)
        if cap.isOpened():
            if fps <= 0:
                fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
            frames = float(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0.0)
            if duration_sec <= 0 and fps > 0 and frames > 0:
                duration_sec = frames / fps
            if width <= 0:
                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            if height <= 0:
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            cap.release()

    return {
        "duration_sec": round(duration_sec, 3),
        "fps": round(fps if fps > 0 else 25.0, 3),
        "width": width,
        "height": height,
        "video_mtime": mtime,
        "recorded_at": recorded_dt.strftime("%Y-%m-%d %H:%M:%S"),
    }


def merge_intervals(
    intervals: List[Tuple[float, float]],
    duration_sec: float = 0.0,
    pre_pad: float = 2.0,
    post_pad: float = 2.0,
    merge_gap: float = 4.0,
    min_duration: float = 1.0,
) -> List[Tuple[float, float]]:
    if not intervals:
        return []

    padded = []
    for s, e in intervals:
        if e < s:
            s, e = e, s
        ps = max(0.0, s - pre_pad)
        pe = min(duration_sec, e + post_pad) if duration_sec > 0 else (e + post_pad)
        padded.append((ps, pe))

    padded.sort(key=lambda x: x[0])
    merged = [[padded[0][0], padded[0][1]]]
    for s, e in padded[1:]:
        if s <= merged[-1][1] + merge_gap:
            merged[-1][1] = max(merged[-1][1], e)
        else:
            merged.append([s, e])

    effective_min = min(min_duration, duration_sec) if duration_sec > 0 else min_duration
    return [
        (round(s, 3), round(e, 3))
        for s, e in merged
        if (e - s) >= max(0.2, effective_min)
    ]


def extract_clip_ffmpeg(
    video_path: str,
    output_path: str,
    start_sec: float,
    end_sec: float,
    mode: str = "reencode",
) -> bool:
    duration = max(0.1, end_sec - start_sec)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    ffmpeg = _ffmpeg_bin()

    if mode == "copy":
        cmd = [
            ffmpeg, "-y", "-ss", f"{start_sec:.3f}", "-i", video_path,
            "-t", f"{duration:.3f}", "-c", "copy", "-avoid_negative_ts", "make_zero",
            output_path,
        ]
    else:
        cmd = [
            ffmpeg, "-y", "-ss", f"{start_sec:.3f}", "-i", video_path,
            "-t", f"{duration:.3f}", "-c:v", "libx264", "-preset", "fast",
            "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k",
            "-movflags", "+faststart", output_path,
        ]

    try:
        proc = subprocess.run(cmd, timeout=300, **_subprocess_kwargs())
        if proc.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 0:
            return True
        if mode == "copy":
            return extract_clip_ffmpeg(video_path, output_path, start_sec, end_sec, mode="reencode")
        return False
    except Exception:
        return False


def concat_clips_ffmpeg(clip_paths: List[str], output_path: str) -> bool:
    valid = [os.path.abspath(p) for p in clip_paths if p and os.path.exists(p)]
    if not valid:
        return False
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    list_file = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as tf:
            list_file = tf.name
            for path in valid:
                escaped = path.replace("\\", "/").replace("'", "'\\''")
                tf.write(f"file '{escaped}'\n")

        cmd = [
            _ffmpeg_bin(), "-y", "-f", "concat", "-safe", "0",
            "-i", list_file, "-c", "copy", "-movflags", "+faststart", output_path,
        ]
        proc = subprocess.run(cmd, timeout=300, **_subprocess_kwargs())
        return proc.returncode == 0 and os.path.exists(output_path) and os.path.getsize(output_path) > 0
    except Exception:
        return False
    finally:
        if list_file and os.path.exists(list_file):
            try:
                os.remove(list_file)
            except OSError:
                pass
