import os
import shutil
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
from ultralytics import YOLO

from core.species_catalog import (
    FEEDER_PRIORITY_SPECIES,
    is_european_species,
    normalize_classifier_label,
)

DEFAULT_SPECIES_REPO = "gfermoto/birdlense-birds-eu"
DEFAULT_SPECIES_FILENAME = "best.pt"
DEFAULT_SPECIES_MODEL_PATH = os.path.join("models", "birdlense-birds-eu.pt")


def ensure_species_model(model_path: str = DEFAULT_SPECIES_MODEL_PATH) -> str:
    if model_path and os.path.exists(model_path):
        return model_path
    if os.path.normpath(model_path) != os.path.normpath(DEFAULT_SPECIES_MODEL_PATH):
        return model_path

    os.makedirs(os.path.dirname(os.path.abspath(model_path)), exist_ok=True)
    from huggingface_hub import hf_hub_download

    cache_dir = os.path.join("models", "_hf_cache")
    downloaded = hf_hub_download(
        repo_id=DEFAULT_SPECIES_REPO,
        filename=DEFAULT_SPECIES_FILENAME,
        local_dir=cache_dir,
    )
    shutil.copy2(downloaded, model_path)
    shutil.rmtree(cache_dir, ignore_errors=True)
    return model_path


def crop_with_padding(
    frame_bgr: np.ndarray,
    box_xyxy: Tuple[float, float, float, float],
    pad_ratio: float = 0.15,
    min_size: int = 24,
) -> Optional[np.ndarray]:
    if frame_bgr is None or frame_bgr.size == 0:
        return None
    h, w = frame_bgr.shape[:2]
    x1, y1, x2, y2 = box_xyxy
    bw, bh = max(1.0, x2 - x1), max(1.0, y2 - y1)
    if bw < min_size or bh < min_size:
        return None

    cx1 = max(0, int(round(x1 - bw * pad_ratio)))
    cy1 = max(0, int(round(y1 - bh * pad_ratio)))
    cx2 = min(w, int(round(x2 + bw * pad_ratio)))
    cy2 = min(h, int(round(y2 + bh * pad_ratio)))
    if cx2 - cx1 < min_size or cy2 - cy1 < min_size:
        return None
    return frame_bgr[cy1:cy2, cx1:cx2].copy()


def estimate_crop_sharpness(crop_bgr: np.ndarray) -> float:
    if crop_bgr is None or crop_bgr.size == 0:
        return 0.0
    gray = cv2.cvtColor(crop_bgr, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(gray, cv2.CV_64F).var())


class BirdSpeciesClassifier:
    def __init__(
        self,
        model_path: str = DEFAULT_SPECIES_MODEL_PATH,
        europe_only: bool = True,
        feeder_boost: float = 1.15,
        conf_threshold: float = 0.40,
        device: Optional[str] = None,
    ):
        self.model_path = ensure_species_model(model_path)
        self.model = YOLO(self.model_path)
        self.europe_only = europe_only
        self.feeder_boost = feeder_boost
        self.conf_threshold = conf_threshold
        self.device = device

        self._class_meta: Dict[int, Tuple[str, str, str, bool]] = {}
        for idx, raw_name in self.model.names.items():
            sci, pl, sci_disp = normalize_classifier_label(raw_name)
            self._class_meta[int(idx)] = (sci, pl, sci_disp, is_european_species(sci))

    def _aggregate_probs(self, probs_vec: np.ndarray) -> Tuple[Dict[str, float], Dict[str, Tuple[str, str]]]:
        merged: Dict[str, float] = defaultdict(float)
        meta_lookup: Dict[str, Tuple[str, str]] = {}

        for idx, p in enumerate(probs_vec):
            pf = float(p)
            if pf <= 1e-6:
                continue
            sci, pl, sci_disp, is_eu = self._class_meta[idx]
            if self.europe_only and not is_eu:
                continue
            merged[sci] += pf
            meta_lookup.setdefault(sci, (pl, sci_disp))

        if not merged:
            return {}, {}

        if self.europe_only and self.feeder_boost > 1.0:
            for sci in merged:
                if sci in FEEDER_PRIORITY_SPECIES:
                    merged[sci] *= self.feeder_boost

        total = sum(merged.values())
        if total > 0:
            for sci in merged:
                merged[sci] /= total

        return merged, meta_lookup

    def classify_crops(
        self,
        crops_bgr: List[np.ndarray],
        weights: Optional[List[float]] = None,
    ) -> Dict:
        valid = [
            (crop, weights[i] if weights and i < len(weights) else 1.0)
            for i, crop in enumerate(crops_bgr)
            if crop is not None and crop.size > 0
        ]
        unknown = {"species_pl": "Ptak (nieokreślony)", "species_sci": "", "confidence": 0.0, "top3": []}
        if not valid:
            return unknown

        imgs = [item[0] for item in valid]
        w_list = [max(0.05, float(item[1])) for item in valid]
        kwargs = {"verbose": False}
        if self.device:
            kwargs["device"] = self.device

        results = self.model.predict(imgs, **kwargs)
        vote_scores: Dict[str, float] = defaultdict(float)
        meta_lookup: Dict[str, Tuple[str, str]] = {}
        weight_sum = 0.0

        for res, weight in zip(results, w_list):
            if res.probs is None:
                continue
            merged, m_info = self._aggregate_probs(res.probs.data.cpu().numpy())
            if not merged:
                continue
            meta_lookup.update(m_info)
            for sci, prob in merged.items():
                vote_scores[sci] += prob * weight
            weight_sum += weight

        if not vote_scores or weight_sum <= 0:
            return unknown

        for sci in vote_scores:
            vote_scores[sci] /= weight_sum

        ranked = sorted(vote_scores.items(), key=lambda x: x[1], reverse=True)
        top3 = [
            {"species_pl": meta_lookup[sci][0], "species_sci": meta_lookup[sci][1], "confidence": round(float(score), 4)}
            for sci, score in ranked[:3]
        ]

        best_sci, best_conf = ranked[0]
        if best_conf < self.conf_threshold:
            return {
                "species_pl": "Ptak (nieokreślony)",
                "species_sci": "",
                "confidence": round(float(best_conf), 4),
                "top3": top3,
            }

        pl_name, sci_disp = meta_lookup[best_sci]
        return {
            "species_pl": pl_name,
            "species_sci": sci_disp,
            "confidence": round(float(best_conf), 4),
            "top3": top3,
        }
