import csv
import json
import os
from collections import defaultdict
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple


def save_result_json(data: Dict, json_path: str) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(json_path)), exist_ok=True)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_result_json(json_path: str) -> Optional[Dict]:
    try:
        with open(json_path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except Exception:
        return None

    if not isinstance(raw, dict):
        return None

    recorded_at = raw.get("recorded_at") or raw.get("analysis_date") or ""
    if int(raw.get("schema_version", 1)) >= 2 and "species_summary" in raw:
        data = dict(raw)
        data["_json_path"] = json_path
        data["recorded_at"] = recorded_at
        data["analysis_date"] = recorded_at
        return data

    # Upgrade legacy v1 records in memory
    species_summary = []
    for det in raw.get("detections", []):
        label = det.get("object", "")
        if not label:
            continue
        occ = int(det.get("occurences", 0))
        species_summary.append({
            "species_pl": label,
            "species_sci": "",
            "category": "bird" if label.lower() == "bird" else "other",
            "visits_count": occ,
            "max_simultaneous": 1 if occ > 0 else 0,
            "presence_sec": 0.0,
            "avg_confidence": float(det.get("avg_confidence", 0.0)),
            "max_confidence": float(det.get("max_confidence", 0.0)),
        })

    return {
        "schema_version": 1,
        "_json_path": json_path,
        "video_name": raw.get("video_name", os.path.basename(json_path)),
        "video_path": raw.get("video_path", ""),
        "video_mtime": raw.get("video_mtime", 0),
        "recorded_at": recorded_at,
        "analysis_date": recorded_at,
        "duration_sec": float(raw.get("duration_sec", 0.0)),
        "active_sec": 0.0,
        "background_removed_sec": 0.0,
        "has_animals": len(species_summary) > 0,
        "total_visits": sum(s["visits_count"] for s in species_summary),
        "unique_species_count": len(species_summary),
        "model_used": raw.get("model_used", ""),
        "detector_model": raw.get("model_used", ""),
        "species_model": "",
        "species_summary": species_summary,
        "tracks": [],
        "clips": [],
        "highlight_path": "",
        "detections": raw.get("detections", []),
    }


def load_all_results(results_dir: str) -> List[Dict]:
    if not results_dir or not os.path.isdir(results_dir):
        return []
    records = []
    for fname in sorted(os.listdir(results_dir), reverse=True):
        if fname.endswith(".json"):
            rec = load_result_json(os.path.join(results_dir, fname))
            if rec is not None:
                records.append(rec)
    return records


def parse_record_datetime(rec: Dict) -> Optional[datetime]:
    raw = rec.get("recorded_at") or rec.get("analysis_date") or ""
    if not raw:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw[:19], fmt)
        except Exception:
            continue
    return None


def filter_records(
    records: List[Dict],
    model_filter: str = "(Wszystkie)",
    date_prefix: Optional[str] = None,
) -> List[Dict]:
    out = []
    for r in records:
        if model_filter and model_filter != "(Wszystkie)" and r.get("model_used", "") != model_filter:
            continue
        if date_prefix:
            rec_date = r.get("recorded_at") or r.get("analysis_date") or ""
            if not rec_date.startswith(date_prefix):
                continue
        out.append(r)
    return out


def aggregate_species_ranking(records: List[Dict]) -> List[Dict]:
    agg: Dict[str, Dict] = {}
    for rec in records:
        for s in rec.get("species_summary", []):
            sp = s.get("species_pl")
            if not sp:
                continue
            row = agg.setdefault(sp, {
                "species_pl": sp,
                "species_sci": s.get("species_sci", ""),
                "visits_count": 0,
                "max_simultaneous": 0,
                "presence_sec": 0.0,
                "videos_with_species": 0,
            })
            row["visits_count"] += int(s.get("visits_count", 0))
            row["max_simultaneous"] = max(row["max_simultaneous"], int(s.get("max_simultaneous", 0)))
            row["presence_sec"] += float(s.get("presence_sec", 0.0))
            row["videos_with_species"] += 1
            if not row["species_sci"] and s.get("species_sci"):
                row["species_sci"] = s["species_sci"]

    result = list(agg.values())
    for r in result:
        r["presence_sec"] = round(r["presence_sec"], 1)
    result.sort(key=lambda x: (-x["visits_count"], -x["presence_sec"], x["species_pl"]))
    return result


def aggregate_hourly(records: List[Dict], species_filter: Optional[str] = None) -> Dict[int, Dict[str, int]]:
    hourly: Dict[int, Dict[str, int]] = {h: defaultdict(int) for h in range(24)}
    no_filter = not species_filter or species_filter == "(Wszystkie)"
    for rec in records:
        dt = parse_record_datetime(rec)
        if not dt:
            continue
        tracks = rec.get("tracks")
        if tracks:
            for tr in tracks:
                sp = tr.get("species_pl", "")
                if sp and (no_filter or sp == species_filter):
                    visit_dt = dt + timedelta(seconds=float(tr.get("first_sec", 0.0)))
                    hourly[visit_dt.hour][sp] += 1
        else:
            for s in rec.get("species_summary", []):
                sp = s.get("species_pl", "")
                if sp and (no_filter or sp == species_filter):
                    hourly[dt.hour][sp] += int(s.get("visits_count", 0))
    return {h: dict(v) for h, v in hourly.items()}


def aggregate_monthly(records: List[Dict], year_month: Optional[str] = None) -> Tuple[List[str], Dict[str, Dict[str, int]]]:
    daily: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for rec in records:
        dt = parse_record_datetime(rec)
        if not dt:
            continue
        if year_month and year_month != "(Wszystkie)" and dt.strftime("%Y-%m") != year_month:
            continue
        day_str = dt.strftime("%Y-%m-%d")
        for s in rec.get("species_summary", []):
            sp = s.get("species_pl", "")
            if sp:
                daily[day_str][sp] += int(s.get("visits_count", 0))

    sorted_days = sorted(daily.keys())
    return sorted_days, {d: dict(daily[d]) for d in sorted_days}


def compute_kpis(records: List[Dict]) -> Dict:
    total_videos = len(records)
    videos_with_animals = sum(1 for r in records if r.get("has_animals"))
    total_visits = sum(int(r.get("total_visits", 0)) for r in records)
    total_duration = sum(float(r.get("duration_sec", 0.0)) for r in records)
    total_active = sum(float(r.get("active_sec", 0.0)) for r in records)
    total_clips = sum(len(r.get("clips", [])) for r in records)
    unique_species = {
        s["species_pl"]
        for r in records
        for s in r.get("species_summary", [])
        if s.get("species_pl")
    }
    bg_pct = ((total_duration - total_active) / total_duration * 100.0) if total_duration > 0 else 0.0
    return {
        "total_videos": total_videos,
        "videos_with_animals": videos_with_animals,
        "empty_videos": total_videos - videos_with_animals,
        "total_visits": total_visits,
        "unique_species": len(unique_species),
        "total_clips": total_clips,
        "total_duration_sec": round(total_duration, 1),
        "total_active_sec": round(total_active, 1),
        "background_pct": round(max(0.0, bg_pct), 1),
    }


def export_records_to_csv(records: List[Dict], save_path: str) -> None:
    all_species = sorted({
        s["species_pl"]
        for r in records
        for s in r.get("species_summary", [])
        if s.get("species_pl")
    })
    fieldnames = (
        ["Wideo", "Data nagrania", "Czas filmu (s)", "Aktywność (s)", "Zwierzęta", "Liczba klipów"]
        + all_species
        + ["Suma wizyt"]
    )
    with open(save_path, "w", newline="", encoding="utf-8-sig") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        for rec in records:
            sp_map = {s["species_pl"]: int(s.get("visits_count", 0)) for s in rec.get("species_summary", [])}
            row = {
                "Wideo": rec.get("video_name", ""),
                "Data nagrania": rec.get("recorded_at", ""),
                "Czas filmu (s)": round(float(rec.get("duration_sec", 0.0)), 1),
                "Aktywność (s)": round(float(rec.get("active_sec", 0.0)), 1),
                "Zwierzęta": "Tak" if rec.get("has_animals") else "Nie",
                "Liczba klipów": len(rec.get("clips", [])),
            }
            total_visits = 0
            for sp in all_species:
                val = sp_map.get(sp, 0)
                row[sp] = val
                total_visits += val
            row["Suma wizyt"] = total_visits
            writer.writerow(row)
