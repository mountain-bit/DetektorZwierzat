import heapq
import math
import os
import threading
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Callable, Dict, List, Optional, Set, Tuple

import cv2
import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFont
from ultralytics import YOLO

from core.classifier import (
    BirdSpeciesClassifier,
    DEFAULT_SPECIES_MODEL_PATH,
    crop_with_padding,
    estimate_crop_sharpness,
)
from core.species_catalog import COCO_ANIMAL_NAMES, DEFAULT_YOLOE_ANIMALS, translate_animal_label
from core.video_utils import (
    concat_clips_ffmpeg,
    extract_clip_ffmpeg,
    merge_intervals,
    probe_video_metadata,
    slugify_filename,
)

RECOMMENDED_DETECTORS = ("yolo26n.pt", "yolo26s.pt", "yoloe-26n-seg.pt")

Box = Tuple[int, int, int, int]
FrameDetections = Dict[int, List[Tuple[int, Box, float]]]


def discover_detector_models(search_dirs: Tuple[str, ...] = (".", "models")) -> List[str]:
    found: List[str] = []
    seen: Set[str] = set()

    for directory in search_dirs:
        if not os.path.isdir(directory):
            continue
        for fname in sorted(os.listdir(directory)):
            lower = fname.lower()
            if not lower.endswith(".pt"):
                continue
            if "-cls" in lower or "birdlense" in lower or fname == "best.pt":
                continue
            if lower not in seen:
                found.append(fname if directory == "." else os.path.join(directory, fname))
                seen.add(lower)

    for rec in RECOMMENDED_DETECTORS:
        if rec.lower() not in seen:
            found.append(rec)
            seen.add(rec.lower())

    def sort_key(path: str) -> Tuple[int, str]:
        base = os.path.basename(path).lower()
        if base == "yolo26n.pt":
            return (0, base)
        if base == "yolo26s.pt":
            return (1, base)
        if base.startswith("yoloe-26"):
            return (2, base)
        return (3, base)

    return sorted(found, key=sort_key)


@dataclass
class PipelineConfig:
    detector_model: str = "yolo26n.pt"
    species_model: str = DEFAULT_SPECIES_MODEL_PATH
    enable_species_classifier: bool = True
    europe_only_filter: bool = True
    tracker: str = "bytetrack.yaml"
    conf_threshold: float = 0.35
    species_conf_threshold: float = 0.40
    frame_stride: int = 2
    min_track_sec: float = 0.5
    min_track_frames: int = 3
    extract_clips: bool = True
    clip_mode: str = "reencode"
    pre_pad_sec: float = 2.0
    post_pad_sec: float = 2.0
    merge_gap_sec: float = 4.0
    min_clip_sec: float = 1.0
    create_highlight_reel: bool = False
    save_thumbnails: bool = True
    yoloe_classes: List[str] = field(default_factory=lambda: list(DEFAULT_YOLOE_ANIMALS))
    max_crops_per_track: int = 5


@dataclass
class _TrackBuffer:
    track_id: int
    first_sec: float
    last_sec: float
    frame_indices: List[int] = field(default_factory=list)
    category_votes: Counter = field(default_factory=Counter)
    conf_sum: float = 0.0
    max_conf: float = 0.0
    best_crops: List[Tuple[float, int, np.ndarray]] = field(default_factory=list)
    best_frame_bgr: Optional[np.ndarray] = None
    best_frame_score: float = -1.0
    best_frame_box: Optional[Box] = None


def _load_font(size: int) -> ImageFont.ImageFont:
    for name in ("arial.ttf", "segoeui.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()


def draw_annotations(
    frame_bgr: np.ndarray,
    boxes_with_labels: List[Tuple[Box, str, Tuple[int, int, int]]],
    header_text: str = "",
) -> np.ndarray:
    pil_img = Image.fromarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(pil_img)
    font = _load_font(max(16, int(frame_bgr.shape[0] * 0.025)))
    header_font = _load_font(max(18, int(frame_bgr.shape[0] * 0.03)))

    for (x1, y1, x2, y2), label, color_rgb in boxes_with_labels:
        draw.rectangle([x1, y1, x2, y2], outline=color_rgb, width=3)
        bbox = draw.textbbox((x1, y1), label, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        ty = max(0, y1 - th - 8)
        draw.rectangle([x1, ty, x1 + tw + 10, ty + th + 6], fill=color_rgb)
        draw.text((x1 + 5, ty + 2), label, fill=(255, 255, 255), font=font)

    if header_text:
        bbox = draw.textbbox((12, 12), header_text, font=header_font)
        draw.rectangle([8, 8, bbox[2] + 12, bbox[3] + 10], fill=(20, 20, 20))
        draw.text((14, 12), header_text, fill=(46, 204, 113), font=header_font)

    return cv2.cvtColor(np.array(pil_img), cv2.COLOR_RGB2BGR)


class AnimalAnalysisPipeline:
    def __init__(self, config: PipelineConfig):
        self.config = config
        self.device = "0" if torch.cuda.is_available() else "cpu"
        self.is_yoloe = "yoloe" in os.path.basename(config.detector_model).lower()

        if self.is_yoloe:
            from ultralytics import YOLOE
            self.detector = YOLOE(config.detector_model)
            self.detector.set_classes(config.yoloe_classes)
            self.animal_class_ids: Optional[List[int]] = None
        else:
            self.detector = YOLO(config.detector_model)
            names = self.detector.names or {}
            coco_hits = [int(cid) for cid, cname in names.items() if str(cname).lower() in COCO_ANIMAL_NAMES]
            self.animal_class_ids = coco_hits or None

        self.classifier: Optional[BirdSpeciesClassifier] = None
        if config.enable_species_classifier:
            self.classifier = BirdSpeciesClassifier(
                model_path=config.species_model,
                europe_only=config.europe_only_filter,
                conf_threshold=config.species_conf_threshold,
                device=self.device,
            )

    def _reset_tracker(self) -> None:
        if getattr(self.detector, "predictor", None) is not None:
            self.detector.predictor = None

    def analyze_video(
        self,
        video_path: str,
        output_dir: str,
        progress_cb: Optional[Callable[[float, str], None]] = None,
        stop_event: Optional[threading.Event] = None,
    ) -> Optional[Dict]:
        self._reset_tracker()
        meta = probe_video_metadata(video_path)
        fps = meta["fps"]
        recorded_at_str = meta["recorded_at"]
        try:
            recorded_dt = datetime.strptime(recorded_at_str, "%Y-%m-%d %H:%M:%S")
        except Exception:
            recorded_dt = datetime.fromtimestamp(meta["video_mtime"])

        tracked = self._track_video(video_path, fps, meta["duration_sec"], progress_cb, stop_event)
        if tracked is None:
            return None
        tracks, frame_detections, duration_sec = tracked

        if progress_cb:
            progress_cb(0.78, "Klasyfikacja gatunków...")
        valid_tracks = self._classify_tracks(tracks, fps, stop_event)
        if valid_tracks is None:
            return None

        species_summary = self._summarize_species(valid_tracks, frame_detections)
        raw_intervals = [(t["first_sec"], t["last_sec"]) for t in valid_tracks.values()]
        merged_intervals = merge_intervals(
            raw_intervals,
            duration_sec=duration_sec,
            pre_pad=self.config.pre_pad_sec,
            post_pad=self.config.post_pad_sec,
            merge_gap=self.config.merge_gap_sec,
            min_duration=self.config.min_clip_sec,
        )

        active_sec = round(sum(e - s for s, e in merged_intervals), 2)
        clips_meta, highlight_path = self._export_clips(
            video_path=video_path,
            output_dir=output_dir,
            recorded_dt=recorded_dt,
            fps=fps,
            intervals=merged_intervals,
            valid_tracks=valid_tracks,
            frame_detections=frame_detections,
            progress_cb=progress_cb,
            stop_event=stop_event,
        )
        if stop_event and stop_event.is_set():
            return None

        tracks_clean = [{k: v for k, v in t.items() if not k.startswith("_")} for t in valid_tracks.values()]
        compat_detections = [
            {
                "object": s["species_pl"],
                "occurences": s["visits_count"],
                "avg_confidence": s["avg_confidence"],
                "max_confidence": s["max_confidence"],
            }
            for s in species_summary
        ]

        if progress_cb:
            progress_cb(1.0, "Gotowe")

        return {
            "schema_version": 2,
            "video_name": os.path.basename(video_path),
            "video_path": video_path,
            "video_mtime": meta["video_mtime"],
            "recorded_at": recorded_at_str,
            "analysis_date": recorded_at_str,
            "duration_sec": duration_sec,
            "fps": fps,
            "active_sec": active_sec,
            "background_removed_sec": round(max(0.0, duration_sec - active_sec), 2),
            "has_animals": len(valid_tracks) > 0,
            "total_visits": len(valid_tracks),
            "unique_species_count": len(species_summary),
            "model_used": os.path.basename(self.config.detector_model),
            "detector_model": self.config.detector_model,
            "species_model": os.path.basename(self.config.species_model) if self.classifier else "",
            "species_summary": species_summary,
            "tracks": tracks_clean,
            "clips": clips_meta,
            "highlight_path": highlight_path,
            "detections": compat_detections,
        }

    def _track_video(
        self,
        video_path: str,
        fps: float,
        duration_sec: float,
        progress_cb: Optional[Callable[[float, str], None]],
        stop_event: Optional[threading.Event],
    ) -> Optional[Tuple[Dict[int, _TrackBuffer], FrameDetections, float]]:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            raise RuntimeError(f"Nie można otworzyć pliku wideo: {video_path}")

        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        if duration_sec <= 0 and total_frames > 0 and fps > 0:
            duration_sec = round(total_frames / fps, 3)

        stride = max(1, int(self.config.frame_stride))
        tracks: Dict[int, _TrackBuffer] = {}
        frame_detections: FrameDetections = defaultdict(list)
        frame_idx = 0
        crop_seq = 0
        fallback_id = 100000

        try:
            while True:
                if stop_event and stop_event.is_set():
                    return None
                ok, frame = cap.read()
                if not ok:
                    break

                if frame_idx % stride == 0:
                    ts_sec = frame_idx / fps
                    kwargs = {
                        "persist": True,
                        "tracker": self.config.tracker,
                        "conf": self.config.conf_threshold,
                        "verbose": False,
                        "device": self.device,
                    }
                    if self.animal_class_ids is not None:
                        kwargs["classes"] = self.animal_class_ids

                    results = self.detector.track(frame, **kwargs)
                    r = results[0] if results else None
                    if r is not None and r.boxes is not None and len(r.boxes) > 0:
                        xyxys = r.boxes.xyxy.cpu().numpy()
                        clss = r.boxes.cls.int().cpu().numpy()
                        confs = r.boxes.conf.cpu().numpy()
                        ids = r.boxes.id.int().cpu().numpy() if r.boxes.id is not None else None

                        for idx_b in range(len(xyxys)):
                            raw_cat = str(self.detector.names.get(int(clss[idx_b]), "animal")).lower()
                            if raw_cat == "bench":
                                continue

                            det_conf = float(confs[idx_b])
                            box: Box = tuple(int(round(v)) for v in xyxys[idx_b])
                            if ids is not None:
                                tid = int(ids[idx_b])
                            else:
                                fallback_id += 1
                                tid = fallback_id

                            frame_detections[frame_idx].append((tid, box, det_conf))

                            buf = tracks.get(tid)
                            if buf is None:
                                buf = _TrackBuffer(track_id=tid, first_sec=ts_sec, last_sec=ts_sec)
                                tracks[tid] = buf
                            else:
                                buf.last_sec = ts_sec

                            buf.frame_indices.append(frame_idx)
                            buf.category_votes[raw_cat] += 1
                            buf.conf_sum += det_conf
                            buf.max_conf = max(buf.max_conf, det_conf)

                            crop = crop_with_padding(frame, box, pad_ratio=0.15)
                            if crop is not None:
                                area = max(1, (box[2] - box[0]) * (box[3] - box[1]))
                                sharp = estimate_crop_sharpness(crop)
                                score = det_conf * math.sqrt(area) * math.log1p(max(0.0, sharp))
                                crop_seq += 1
                                entry = (score, crop_seq, crop)
                                if len(buf.best_crops) < self.config.max_crops_per_track:
                                    heapq.heappush(buf.best_crops, entry)
                                elif score > buf.best_crops[0][0]:
                                    heapq.heapreplace(buf.best_crops, entry)

                                if score > buf.best_frame_score:
                                    buf.best_frame_score = score
                                    buf.best_frame_bgr = frame.copy()
                                    buf.best_frame_box = box

                    if progress_cb and total_frames > 0 and (frame_idx % (stride * 15) == 0):
                        pct = min(0.75, (frame_idx / total_frames) * 0.75)
                        progress_cb(pct, f"Śledzenie: {int(pct * 100)}%")

                frame_idx += 1
        finally:
            cap.release()

        if duration_sec <= 0 and frame_idx > 0:
            duration_sec = round(frame_idx / fps, 3)

        return tracks, frame_detections, duration_sec

    def _classify_tracks(
        self,
        tracks: Dict[int, _TrackBuffer],
        fps: float,
        stop_event: Optional[threading.Event],
    ) -> Optional[Dict[int, Dict]]:
        valid_tracks: Dict[int, Dict] = {}
        stride = max(1, int(self.config.frame_stride))
        min_frames_eff = max(1, math.ceil(self.config.min_track_frames / stride))

        for tid, buf in tracks.items():
            if stop_event and stop_event.is_set():
                return None

            span_sec = buf.last_sec - buf.first_sec
            n_hits = len(buf.frame_indices)
            if span_sec < self.config.min_track_sec and n_hits < min_frames_eff:
                continue

            dom_cat = buf.category_votes.most_common(1)[0][0]
            avg_det_conf = buf.conf_sum / max(1, n_hits)
            species_pl = translate_animal_label(dom_cat)
            species_sci = ""
            species_conf = avg_det_conf
            top3 = []

            if dom_cat == "bird" and self.classifier is not None and buf.best_crops:
                ordered = sorted(buf.best_crops, key=lambda x: x[0], reverse=True)
                cls_res = self.classifier.classify_crops(
                    [c[2] for c in ordered],
                    weights=[c[0] for c in ordered],
                )
                species_pl = cls_res["species_pl"]
                species_sci = cls_res["species_sci"]
                species_conf = cls_res["confidence"] if cls_res["confidence"] > 0 else avg_det_conf
                top3 = cls_res["top3"]

            valid_tracks[tid] = {
                "track_id": tid,
                "category": dom_cat,
                "species_pl": species_pl,
                "species_sci": species_sci,
                "species_conf": round(float(species_conf), 4),
                "det_avg_conf": round(float(avg_det_conf), 4),
                "det_max_conf": round(float(buf.max_conf), 4),
                "first_sec": round(buf.first_sec, 3),
                "last_sec": round(buf.last_sec, 3),
                "presence_sec": round(max(span_sec, (n_hits * stride) / fps), 3),
                "frames_seen": n_hits,
                "top3": top3,
                "_buf": buf,
            }

        return valid_tracks

    def _summarize_species(
        self,
        valid_tracks: Dict[int, Dict],
        frame_detections: FrameDetections,
    ) -> List[Dict]:
        max_simul: Dict[str, int] = defaultdict(int)
        for dets in frame_detections.values():
            frame_counts = Counter()
            seen_tids: Set[int] = set()
            for tid, _, _ in dets:
                if tid in valid_tracks and tid not in seen_tids:
                    seen_tids.add(tid)
                    frame_counts[valid_tracks[tid]["species_pl"]] += 1
            for sp, cnt in frame_counts.items():
                if cnt > max_simul[sp]:
                    max_simul[sp] = cnt

        by_species: Dict[str, Dict] = {}
        for tr in valid_tracks.values():
            sp = tr["species_pl"]
            entry = by_species.setdefault(sp, {
                "species_pl": sp,
                "species_sci": tr["species_sci"],
                "category": tr["category"],
                "visits_count": 0,
                "max_simultaneous": max_simul.get(sp, 1),
                "presence_sec": 0.0,
                "conf_sum": 0.0,
                "max_confidence": 0.0,
            })
            entry["visits_count"] += 1
            entry["presence_sec"] += tr["presence_sec"]
            entry["conf_sum"] += tr["species_conf"]
            entry["max_confidence"] = max(entry["max_confidence"], tr["species_conf"])
            if not entry["species_sci"] and tr["species_sci"]:
                entry["species_sci"] = tr["species_sci"]

        summary = []
        for _, e in sorted(by_species.items(), key=lambda x: (-x[1]["visits_count"], x[0])):
            summary.append({
                "species_pl": e["species_pl"],
                "species_sci": e["species_sci"],
                "category": e["category"],
                "visits_count": e["visits_count"],
                "max_simultaneous": e["max_simultaneous"],
                "presence_sec": round(e["presence_sec"], 2),
                "avg_confidence": round(e["conf_sum"] / max(1, e["visits_count"]), 4),
                "max_confidence": round(e["max_confidence"], 4),
            })
        return summary

    def _export_clips(
        self,
        video_path: str,
        output_dir: str,
        recorded_dt: datetime,
        fps: float,
        intervals: List[Tuple[float, float]],
        valid_tracks: Dict[int, Dict],
        frame_detections: FrameDetections,
        progress_cb: Optional[Callable[[float, str], None]],
        stop_event: Optional[threading.Event],
    ) -> Tuple[List[Dict], str]:
        if not intervals or not (self.config.extract_clips or self.config.save_thumbnails):
            return [], ""

        if progress_cb:
            progress_cb(0.85, f"Wycinanie klipów ({len(intervals)})...")

        clips_dir = os.path.join(output_dir, "clips")
        thumbs_dir = os.path.join(output_dir, "thumbs")
        if self.config.extract_clips:
            os.makedirs(clips_dir, exist_ok=True)
        if self.config.save_thumbnails:
            os.makedirs(thumbs_dir, exist_ok=True)

        video_stem = slugify_filename(os.path.splitext(os.path.basename(video_path))[0], max_len=24)
        stride = max(1, int(self.config.frame_stride))
        clips_meta: List[Dict] = []
        extracted_paths: List[str] = []

        for idx, (c_start, c_end) in enumerate(intervals, start=1):
            if stop_event and stop_event.is_set():
                return clips_meta, ""

            overlapping = [
                t for t in valid_tracks.values()
                if t["last_sec"] >= c_start and t["first_sec"] <= c_end
            ]
            sp_list = [sp for sp, _ in Counter(t["species_pl"] for t in overlapping).most_common()]
            primary_sp = sp_list[0] if sp_list else "zwierze"

            start_f, end_f = int(c_start * fps), int(c_end * fps)
            max_animals = max(
                (
                    len({tid for tid, _, _ in dets if tid in valid_tracks})
                    for f_i, dets in frame_detections.items()
                    if start_f <= f_i <= end_f
                ),
                default=1,
            )
            max_animals = max(1, max_animals)

            ts_prefix = (recorded_dt + timedelta(seconds=c_start)).strftime("%Y-%m-%d_%H-%M-%S")
            base_name = f"{ts_prefix}_{slugify_filename(primary_sp, 28)}_x{max_animals}_{video_stem}_{idx:02d}"

            thumb_path = ""
            if self.config.save_thumbnails and overlapping:
                best = max(overlapping, key=lambda t: t["_buf"].best_frame_score)
                buf: _TrackBuffer = best["_buf"]
                if buf.best_frame_bgr is not None:
                    img = buf.best_frame_bgr.copy()
                    if buf.best_frame_box is not None:
                        lbl = f"{best['species_pl']} ({int(best['species_conf'] * 100)}%)"
                        img = draw_annotations(img, [(buf.best_frame_box, lbl, (46, 204, 113))])
                    thumb_path = os.path.join(thumbs_dir, f"{base_name}.jpg")
                    cv2.imwrite(thumb_path, img, [int(cv2.IMWRITE_JPEG_QUALITY), 88])

            clip_path = ""
            if self.config.extract_clips:
                candidate = os.path.join(clips_dir, f"{base_name}.mp4")
                if self.config.clip_mode == "annotated":
                    ok = self._render_annotated_clip(
                        video_path, candidate, c_start, c_end, fps, frame_detections, valid_tracks, stride
                    )
                else:
                    ok = extract_clip_ffmpeg(video_path, candidate, c_start, c_end, mode=self.config.clip_mode)
                if ok:
                    clip_path = candidate
                    extracted_paths.append(clip_path)

            clips_meta.append({
                "clip_path": clip_path,
                "thumbnail_path": thumb_path,
                "start_sec": c_start,
                "end_sec": c_end,
                "duration_sec": round(c_end - c_start, 2),
                "species_present": sp_list,
                "visits_in_clip": len(overlapping),
                "max_animals": max_animals,
            })

        highlight_path = ""
        if self.config.create_highlight_reel and len(extracted_paths) > 1:
            hl_dir = os.path.join(output_dir, "highlights")
            os.makedirs(hl_dir, exist_ok=True)
            hl_candidate = os.path.join(
                hl_dir, f"{recorded_dt.strftime('%Y-%m-%d_%H-%M-%S')}_{video_stem}_skrot.mp4"
            )
            if concat_clips_ffmpeg(extracted_paths, hl_candidate):
                highlight_path = hl_candidate

        return clips_meta, highlight_path

    def _render_annotated_clip(
        self,
        video_path: str,
        output_path: str,
        start_sec: float,
        end_sec: float,
        fps: float,
        frame_detections: FrameDetections,
        valid_tracks: Dict[int, Dict],
        stride: int,
    ) -> bool:
        cap = cv2.VideoCapture(video_path)
        if not cap.isOpened():
            return False

        width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1280)
        height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 720)
        start_f = max(0, int(start_sec * fps))
        end_f = int(end_sec * fps)

        os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
        writer = cv2.VideoWriter(output_path, cv2.VideoWriter_fourcc(*"mp4v"), fps, (width, height))
        if not writer.isOpened():
            cap.release()
            return False

        cap.set(cv2.CAP_PROP_POS_FRAMES, start_f)
        cur_f = start_f
        last_boxes: List[Tuple[Box, str, Tuple[int, int, int]]] = []
        last_sample_f = -999

        try:
            while cur_f <= end_f:
                ok, frame = cap.read()
                if not ok:
                    break
                if cur_f in frame_detections:
                    last_boxes = [
                        (box, f"#{tid} {valid_tracks[tid]['species_pl']} ({int(valid_tracks[tid]['species_conf'] * 100)}%)", (46, 204, 113))
                        for tid, box, _ in frame_detections[cur_f]
                        if tid in valid_tracks
                    ]
                    last_sample_f = cur_f
                elif cur_f - last_sample_f > stride * 2:
                    last_boxes = []

                if last_boxes:
                    frame = draw_annotations(frame, last_boxes, header_text=f"Zwierzęta w kadrze: {len(last_boxes)}")
                writer.write(frame)
                cur_f += 1
        finally:
            cap.release()
            writer.release()

        return os.path.exists(output_path) and os.path.getsize(output_path) > 0
