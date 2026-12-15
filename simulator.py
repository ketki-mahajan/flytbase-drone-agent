import re
from typing import List, Dict, Any

SCENARIOS: Dict[str, List[Dict[str, Any]]] = {
    "Overhead Property Gathering (drone_sample.mp4)": [
        {
            "frame_number": 1,
            "timestamp": "16:30",
            "zone": "courtyard",
            "altitude_m": 35.0,
            "caption": "Overhead shot: people gathered near blue and white tents beside road with parked cars",
        },
        {
            "frame_number": 2,
            "timestamp": "16:32",
            "zone": "road",
            "altitude_m": 35.0,
            "caption": "Overhead shot: group along road and blue car parked on lower edge with long shadows",
        },
        {
            "frame_number": 3,
            "timestamp": "16:34",
            "zone": "courtyard",
            "altitude_m": 35.0,
            "caption": "Overhead shot: people near white tent and upper buildings with parked white vehicles",
        },
        {
            "frame_number": 4,
            "timestamp": "16:36",
            "zone": "road",
            "altitude_m": 35.0,
            "caption": "Overhead shot: people along roadway near parked vehicles and light-colored car at bottom",
        },
    ],
    "Midnight Gate Loitering + Repeat Truck": [
        {
            "frame_number": 1,
            "timestamp": "00:01",
            "zone": "main_gate",
            "altitude_m": 18.0,
            "caption": "Person loitering near main gate looking toward property",
        },
        {
            "frame_number": 2,
            "timestamp": "00:04",
            "zone": "main_gate",
            "altitude_m": 16.5,
            "caption": "Same person still loitering at main gate",
        },
        {
            "frame_number": 3,
            "timestamp": "08:15",
            "zone": "garage",
            "altitude_m": 22.0,
            "caption": "Blue Ford F150 entering garage",
        },
        {
            "frame_number": 4,
            "timestamp": "12:00",
            "zone": "garage",
            "altitude_m": 22.0,
            "caption": "Blue Ford F150 spotted at garage",
        },
    ],
}


def parse_hour(timestamp: str) -> int:
    match = re.match(r"^\s*(\d{1,2}):(\d{2})\s*$", timestamp)
    if not match:
        raise ValueError(f"Invalid timestamp '{timestamp}'. Use HH:MM like 00:01 or 16:30.")
    hour = int(match.group(1))
    minute = int(match.group(2))
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"Out-of-range timestamp '{timestamp}'.")
    return hour


def parse_custom_lines(text: str) -> List[Dict[str, Any]]:
    items: List[Dict[str, Any]] = []
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    for idx, line in enumerate(lines, start=1):
        parts = [p.strip() for p in line.split(",")]
        if len(parts) < 4:
            raise ValueError(
                f"Line {idx} needs 4 comma-separated parts: 'HH:MM, zone, altitude_m, description'"
            )
        ts = parts[0]
        parse_hour(ts)
        zone = parts[1].lower().replace(" ", "_")
        altitude_m = float(parts[2])
        caption = ", ".join(parts[3:])
        items.append(
            {
                "frame_number": idx,
                "timestamp": ts,
                "zone": zone,
                "altitude_m": altitude_m,
                "caption": caption,
            }
        )
    return items