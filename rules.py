from dataclasses import dataclass
from typing import List, Dict, Any, Optional


RESTRICTED_ZONES = {"perimeter_fence", "server_room", "restricted_area", "vault"}
NIGHT_HOURS = set(range(22, 24)) | set(range(0, 5))  # 22:00 - 04:59
LOW_ALTITUDE_THRESHOLD_M = 15.0
LOITER_MINUTES_THRESHOLD = 3


@dataclass
class Alert:
    severity: str  # "LOW", "MEDIUM", "HIGH"
    timestamp: str
    zone: str
    message: str
    recommendation: str


def _to_minutes(ts: str) -> int:
    parts = ts.strip().split(":")
    return int(parts[0]) * 60 + int(parts[1])


def _elapsed_minutes(prev_ts: str, curr_ts: str) -> int:
    diff = _to_minutes(curr_ts) - _to_minutes(prev_ts)
    if diff < 0:
        diff += 24 * 60
    return diff


def evaluate_alerts(record: Dict[str, Any], state: Dict[str, Any]) -> List[Alert]:
    alerts: List[Alert] = []
    ts = record["timestamp"]
    hour = int(record["hour"])
    zone = record["zone"]
    altitude_m = float(record["altitude_m"])
    objects = record["objects"]
    is_night = hour in NIGHT_HOURS

    # 1. Restricted zone alert
    if zone in RESTRICTED_ZONES and ("person" in objects or "car" in objects or "truck" in objects):
        severity = "HIGH" if is_night else "MEDIUM"
        alerts.append(
            Alert(
                severity=severity,
                timestamp=ts,
                zone=zone,
                message=f"Activity detected in restricted zone '{zone}' ({', '.join(objects)}) at {ts}.",
                recommendation="Dispatch security check and verify authorization for this restricted zone.",
            )
        )

    # 2. Time-windowed person loitering alert
    loiter_tracker: Optional[Dict[str, Any]] = state.get("person_dwell")
    if loiter_tracker is not None and loiter_tracker.get("active"):
        dwell_mins = loiter_tracker.get("elapsed_minutes", 0)
        if dwell_mins >= LOITER_MINUTES_THRESHOLD:
            severity = "HIGH" if is_night else "MEDIUM"
            alerts.append(
                Alert(
                    severity=severity,
                    timestamp=ts,
                    zone=zone,
                    message=(
                        f"Person loitering in '{zone}' for ~{dwell_mins} min "
                        f"(since {loiter_tracker.get('start_ts')}) at {ts}."
                    ),
                    recommendation="Hold drone hover over zone and alert on-site security.",
                )
            )

    # 3. Low-altitude telemetry anomaly alert
    if altitude_m < LOW_ALTITUDE_THRESHOLD_M:
        alerts.append(
            Alert(
                severity="LOW",
                timestamp=ts,
                zone=zone,
                message=f"Low drone altitude ({altitude_m:.1f}m < {LOW_ALTITUDE_THRESHOLD_M:.1f}m) over '{zone}' at {ts}.",
                recommendation="Confirm low-altitude inspection mode and maintain safe obstacle clearance.",
            )
        )

    return alerts