from pathlib import Path
from typing import List, Dict, Any, Optional
import cv2


def extract_video_frames(
    video_path: str,
    output_dir: str = "snapshots",
    every_seconds: float = 2.0,
    max_frames: int = 8,
    base_timestamp: str = "16:30",
    default_zone: str = "courtyard",
    default_altitude_m: float = 35.0,
    gemini_api_key: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Sample frames from a video file, save PNG snapshots, and build frame records
    compatible with DroneSecurityAgent.run_stream().
    """
    src = Path(video_path)
    if not src.exists():
        raise FileNotFoundError(f"Video file not found: {video_path}")

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(str(src))
    if not cap.isOpened():
        raise RuntimeError(f"Could not open video stream: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    step_frames = max(1, int(round(fps * every_seconds)))

    start_h, start_m = [int(x) for x in base_timestamp.strip().split(":")]
    start_total_mins = start_h * 60 + start_m

    records: List[Dict[str, Any]] = []
    frame_idx = 0
    saved_count = 0

    while saved_count < max_frames:
        ok, bgr_frame = cap.read()
        if not ok:
            break

        if frame_idx % step_frames == 0:
            saved_count += 1
            elapsed_mins = int(round((frame_idx / fps) / 60.0))
            cur_mins = (start_total_mins + elapsed_mins) % (24 * 60)
            ts = f"{cur_mins // 60:02d}:{cur_mins % 60:02d}"

            snap_path = out_dir / f"frame_{saved_count:02d}_{ts.replace(':', '')}.jpg"
            cv2.imwrite(str(snap_path), bgr_frame)

            caption = _describe_frame_with_gemini(
                image_path=snap_path,
                timestamp=ts,
                zone=default_zone,
                altitude_m=default_altitude_m,
                api_key=gemini_api_key,
            ) or (
                f"Extracted frame {saved_count} at {frame_idx / fps:.1f}s "
                f"({total_frames} total frames in clip)"
            )

            records.append(
                {
                    "frame_number": saved_count,
                    "timestamp": ts,
                    "zone": default_zone,
                    "altitude_m": default_altitude_m,
                    "caption": caption,
                    "snapshot_path": str(snap_path),
                }
            )

        frame_idx += 1

    cap.release()
    return records


def _describe_frame_with_gemini(
    image_path: Path,
    timestamp: str,
    zone: str,
    altitude_m: float,
    api_key: Optional[str] = None,
) -> Optional[str]:
    if not api_key:
        return None
    try:
        from google import genai
        from PIL import Image

        client = genai.Client(api_key=api_key)
        img = Image.open(image_path)
        resp = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[
                img,
                (
                    f"You are a drone security analyst inspecting a frame at {timestamp} "
                    f"over zone '{zone}' at {altitude_m}m altitude. "
                    "Write ONE concise factual sentence describing visible people, vehicles, "
                    "structures, and any potential security concern."
                ),
            ],
        )
        if resp.text and resp.text.strip():
            return resp.text.strip().splitlines()[0]
    except Exception:
        return None
    return None