import os
import re
from collections import Counter, defaultdict
from typing import List, Dict, Any, Optional

from indexer import FrameIndexer
from rules import evaluate_alerts, Alert, _elapsed_minutes
from simulator import parse_hour

OBJECT_KEYWORDS = {
    "person": ["person", "people", "man", "woman", "group", "crowd", "pedestrian", "someone"],
    "car": ["car", "cars", "vehicle", "vehicles", "sedan", "suv"],
    "truck": ["truck", "f150", "pickup"],
    "van": ["van", "delivery"],
    "tent": ["tent", "tents", "canopy", "canopies"],
    "building": ["building", "buildings", "structure"],
}


def extract_objects(caption: str) -> List[str]:
    low = caption.lower()
    detected: List[str] = []
    for label, keywords in OBJECT_KEYWORDS.items():
        if any(re.search(rf"\b{re.escape(kw)}\b", low) for kw in keywords):
            detected.append(label)
    return detected or ["unknown_object"]


def extract_subject_key(caption: str) -> Optional[str]:
    low = caption.lower()
    if "blue ford f150" in low or "f150" in low:
        return "blue_ford_f150"
    if "blue car" in low:
        return "blue_car"
    if "person" in low or "someone" in low:
        return "person"
    return None


class DroneSecurityAgent:
    def __init__(self, db_path: str = ":memory:", gemini_api_key: Optional[str] = None):
        self.indexer = FrameIndexer(db_path=db_path)
        self.logs: List[str] = []
        self.alerts: List[Alert] = []
        self.state: Dict[str, Any] = {
            "total_frames": 0,
            "subject_counts": Counter(),
            "subject_history": defaultdict(list),
            "zone_person_streak": defaultdict(int),
            "person_dwell": {
                "zone": None,
                "start_ts": None,
                "last_ts": None,
                "elapsed_minutes": 0,
                "active": False,
            },
        }
        self.api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")

    def process_frame(self, raw_frame: Dict[str, Any]) -> Dict[str, Any]:
        ts = raw_frame["timestamp"]
        hour = parse_hour(ts)
        zone = raw_frame["zone"].strip().lower().replace(" ", "_")
        altitude_m = float(raw_frame["altitude_m"])
        caption = raw_frame["caption"].strip()

        objects = extract_objects(caption)
        subject_key = extract_subject_key(caption)

        if "person" in objects:
            for key in list(self.state["zone_person_streak"].keys()):
                if key[0] != zone:
                    self.state["zone_person_streak"][key] = 0
            self.state["zone_person_streak"][(zone, "person")] += 1
        else:
            self.state["zone_person_streak"].clear()

        dwell = self.state["person_dwell"]
        if "person" in objects:
            if dwell["zone"] == zone and dwell["start_ts"] is not None:
                gap = _elapsed_minutes(dwell["last_ts"], ts)
                if gap <= 15:
                    dwell["last_ts"] = ts
                    dwell["elapsed_minutes"] = _elapsed_minutes(dwell["start_ts"], ts)
                    dwell["active"] = True
                else:
                    dwell.update({
                        "zone": zone,
                        "start_ts": ts,
                        "last_ts": ts,
                        "elapsed_minutes": 0,
                        "active": False,
                    })
            else:
                dwell.update({
                    "zone": zone,
                    "start_ts": ts,
                    "last_ts": ts,
                    "elapsed_minutes": 0,
                    "active": False,
                })
        else:
            dwell.update({
                "zone": None,
                "start_ts": None,
                "last_ts": None,
                "elapsed_minutes": 0,
                "active": False,
            })

        repeat_suffix = ""
        if subject_key:
            self.state["subject_counts"][subject_key] += 1
            count = self.state["subject_counts"][subject_key]
            prior_zones = [z for _, z in self.state["subject_history"][subject_key]]
            self.state["subject_history"][subject_key].append((ts, zone))
            if count > 1:
                repeat_suffix = f" [Seen #{count} today; prior zones: {prior_zones}]"

        formatted_cap = caption[0].upper() + caption[1:] if caption else "Frame observed"
        if not formatted_cap.endswith("."):
            formatted_cap += "."
        zone_label = zone.replace("_", " ")
        if zone_label in formatted_cap.lower():
            log_entry = f"{formatted_cap[:-1]}, {ts}{repeat_suffix}."
        else:
            log_entry = f"{formatted_cap[:-1]} at {zone_label}, {ts}{repeat_suffix}."

        record = {
            "frame_number": raw_frame["frame_number"],
            "timestamp": ts,
            "hour": hour,
            "zone": zone,
            "altitude_m": altitude_m,
            "caption": caption,
            "log_entry": log_entry,
            "objects": objects,
            "snapshot_path": raw_frame.get("snapshot_path"),
        }

        self.indexer.index_frame(record)
        self.logs.append(log_entry)
        self.state["total_frames"] += 1

        new_alerts = evaluate_alerts(record, self.state)
        self.alerts.extend(new_alerts)

        return {"record": record, "alerts": new_alerts}

    def run_stream(self, frames: List[Dict[str, Any]]) -> None:
        for frame in frames:
            self.process_frame(frame)

    def one_sentence_summary(self) -> str:
        frames = self.indexer.all_frames()
        if not frames:
            return "No frames have been indexed yet."

        if self.api_key:
            try:
                from google import genai
                client = genai.Client(api_key=self.api_key)
                frame_lines = "\n".join(
                    f"[{f['timestamp']} | {f['zone']} | {f['altitude_m']}m] {f['caption']}"
                    for f in frames
                )
                alert_lines = "\n".join(f"- [{a.severity}] {a.message}" for a in self.alerts)
                resp = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=(
                        "Write strictly ONE concise sentence summarizing the drone's property observations, "
                        "key objects/zones, and any security alerts.\n\n"
                        f"Frames:\n{frame_lines}\n\nAlerts:\n{alert_lines or 'None'}"
                    ),
                )
                if resp.text and resp.text.strip():
                    return resp.text.strip().splitlines()[0]
            except Exception:
                pass

        counts = Counter()
        for f in frames:
            for obj in f["objects"]:
                counts[obj] += 1
        obj_summary = ", ".join(f"{k} ({v})" for k, v in counts.items())
        alert_summary = (
            f" and raised {len(self.alerts)} alert(s)" if self.alerts else " with no alerts raised"
        )
        return (
            f"From {frames[0]['timestamp']} to {frames[-1]['timestamp']} across {len(frames)} frames, "
            f"the drone tracked {obj_summary}{alert_summary}."
        )

    def answer_followup(self, question: str) -> str:
        frames = self.indexer.all_frames()
        if not frames:
            return "No frames indexed yet. Run a scenario or enter frame data first."

        if self.api_key:
            try:
                from google import genai
                client = genai.Client(api_key=self.api_key)
                frame_lines = "\n".join(
                    f"Frame {f['frame_number']} | {f['timestamp']} | zone={f['zone']} | "
                    f"alt={f['altitude_m']}m | objects={','.join(f['objects'])} | {f['caption']}"
                    for f in frames
                )
                alert_lines = "\n".join(
                    f"[{a.severity}] {a.timestamp} ({a.zone}): {a.message} -> {a.recommendation}"
                    for a in self.alerts
                )
                resp = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=(
                        "Answer the property owner's question concisely using ONLY the indexed frames "
                        "and alerts below.\n\n"
                        f"Frames:\n{frame_lines}\n\nAlerts:\n{alert_lines or 'None'}\n\n"
                        f"Question: {question}"
                    ),
                )
                if resp.text and resp.text.strip():
                    return resp.text.strip()
            except Exception:
                pass

        q = question.strip().lower()
        if any(tok in q for tok in {"object", "what was in", "seen", "detected", "present"}):
            counts = Counter()
            for f in frames:
                for obj in f["objects"]:
                    counts[obj] += 1
            return "Objects in the video/stream: " + ", ".join(
                f"{k} ({v} frame{'s' if v > 1 else ''})" for k, v in counts.items()
            ) + "."

        if any(tok in q for tok in {"how many times", "f150", "truck", "car", "repeat", "twice"}):
            matched = [
                f for f in frames
                if any(t in f["caption"].lower() or t in f["objects"] for t in {"truck", "f150", "car"})
            ]
            times = ", ".join(f"{f['timestamp']} in {f['zone']}" for f in matched) or "none"
            return f"Vehicle-related frames ({len(matched)}): {times}."

        if any(tok in q for tok in {"alert", "loiter", "security", "warning"}):
            if not self.alerts:
                return "No alerts were raised during this sequence."
            return "Alerts: " + " | ".join(
                f"[{a.severity}] {a.message} ({a.recommendation})" for a in self.alerts
            )

        return (
            f"Indexed {len(frames)} frames ({frames[0]['timestamp']}–{frames[-1]['timestamp']}) "
            f"with {len(self.alerts)} alert(s). Ask about objects, vehicles, or alerts."
        )