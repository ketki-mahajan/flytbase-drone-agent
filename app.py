from pathlib import Path
import pandas as pd
import streamlit as st
from agent import DroneSecurityAgent
from simulator import SCENARIOS, parse_custom_lines
from video_extractor import extract_video_frames

st.set_page_config(page_title="Drone Security Analyst Agent", layout="wide")
st.title("Drone Security Analyst Agent")
st.caption("Telemetry + frame analysis, cross-frame memory, rule-based alerts, and searchable frame index.")

video_path = Path("drone_sample.mp4")

with st.sidebar:
    st.header("Controls")
    scenario_options = list(SCENARIOS.keys()) + ["Extract Video Frames (OpenCV)", "Custom Input"]
    scenario_choice = st.selectbox("Select Scenario", scenario_options)

    custom_input = ""
    uploaded_video = None
    every_sec = 2.0
    max_vid_frames = 6
    vid_start_ts = "16:30"
    vid_zone = "courtyard"
    vid_alt = 35.0

    if scenario_choice == "Extract Video Frames (OpenCV)":
        uploaded_video = st.file_uploader("Upload Drone Video (.mp4)", type=["mp4"])
        every_sec = st.number_input("Sample Every (seconds)", min_value=0.5, max_value=30.0, value=2.0, step=0.5)
        max_vid_frames = st.number_input("Max Frames to Extract", min_value=1, max_value=20, value=6, step=1)
        vid_start_ts = st.text_input("Start Timestamp (HH:MM)", value="16:30")
        vid_zone = st.text_input("Zone", value="courtyard")
        vid_alt = st.number_input("Altitude (m)", min_value=1.0, max_value=500.0, value=35.0, step=1.0)
    elif scenario_choice == "Custom Input":
        custom_input = st.text_area(
            "Frames (HH:MM, zone, altitude_m, description)",
            value=(
                "16:30, courtyard, 35.0, Overhead shot: people near tents and parked cars\n"
                "00:01, main_gate, 18.0, Person loitering near main gate at night\n"
                "12:00, garage, 22.0, Blue Ford F150 spotted at garage"
            ),
            height=130,
        )

    run_clicked = st.button("Analyze Stream", type="primary", use_container_width=True)

if "agent" not in st.session_state:
    initial_agent = DroneSecurityAgent(gemini_api_key=None)
    initial_agent.run_stream(SCENARIOS["Overhead Property Gathering (drone_sample.mp4)"])
    st.session_state.agent = initial_agent
    st.session_state.active_scenario = "Overhead Property Gathering (drone_sample.mp4)"

if run_clicked:
    try:
        if scenario_choice == "Extract Video Frames (OpenCV)":
            if uploaded_video is not None:
                upload_dir = Path("extracted_snapshots")
                upload_dir.mkdir(parents=True, exist_ok=True)
                target_video_path = upload_dir / f"uploaded_{uploaded_video.name}"
                target_video_path.write_bytes(uploaded_video.getbuffer())
            else:
                target_video_path = video_path

            frames_to_run = extract_video_frames(
                video_path=str(target_video_path),
                every_seconds=float(every_sec),
                max_frames=int(max_vid_frames),
                base_timestamp=vid_start_ts,
                default_zone=vid_zone,
                default_altitude_m=float(vid_alt),
                gemini_api_key=None,
            )
        elif scenario_choice == "Custom Input":
            frames_to_run = parse_custom_lines(custom_input)
        else:
            frames_to_run = SCENARIOS[scenario_choice]

        new_agent = DroneSecurityAgent(gemini_api_key=None)
        new_agent.run_stream(frames_to_run)
        st.session_state.agent = new_agent
        st.session_state.active_scenario = scenario_choice
    except Exception as exc:
        st.error(f"Could not process stream: {exc}")

agent: DroneSecurityAgent = st.session_state.agent
agent.api_key = None
all_frames = agent.indexer.all_frames()

st.subheader("One-Sentence Video / Patrol Summary")
st.info(agent.one_sentence_summary())

m1, m2, m3 = st.columns(3)
m1.metric("Indexed Frames", len(all_frames))
m2.metric("Activity Logs", len(agent.logs))
m3.metric("Alerts Raised", len(agent.alerts))

if st.session_state.get("active_scenario") == "Overhead Property Gathering (drone_sample.mp4)" and video_path.exists():
    st.subheader("Source Drone Clip (`drone_sample.mp4`)")
    st.video(str(video_path))

snapshots = [
    f for f in all_frames
    if f.get("snapshot_path") and Path(f["snapshot_path"]).exists()
]
if snapshots:
    st.subheader("Extracted Frame Snapshots")
    cols = st.columns(min(3, len(snapshots)))
    for idx, snap in enumerate(snapshots):
        with cols[idx % len(cols)]:
            st.image(
                snap["snapshot_path"],
                caption=f"Frame {snap['frame_number']} ({snap['timestamp']}) — {snap['caption']}",
                use_container_width=True,
            )

st.divider()

col_alerts, col_logs = st.columns(2)

with col_alerts:
    st.subheader("Alerts")
    if not agent.alerts:
        st.success("No security alerts raised for this sequence.")
    else:
        severity_filter = st.selectbox(
            "Filter by Severity",
            options=["ALL", "HIGH", "MEDIUM", "LOW"],
            index=0,
        )
        visible_alerts = (
            agent.alerts
            if severity_filter == "ALL"
            else [a for a in agent.alerts if a.severity == severity_filter]
        )
        if not visible_alerts:
            st.info(f"No {severity_filter} alerts raised for this sequence.")
        else:
            for alert in visible_alerts:
                callout = st.error if alert.severity == "HIGH" else st.warning
                callout(f"**[{alert.severity}]** {alert.message}\n\n*Action:* {alert.recommendation}")

with col_logs:
    st.subheader("Logs")
    for entry in agent.logs:
        st.write(f"- {entry}")

st.divider()

if all_frames:
    st.subheader("Operational Breakdown (By Zone & Object)")
    c1, c2 = st.columns(2)

    zone_counts = pd.Series([f["zone"] for f in all_frames]).value_counts()
    with c1:
        st.caption("Frames by Zone")
        st.bar_chart(zone_counts)

    obj_series = pd.Series([obj for f in all_frames for obj in f["objects"]])
    with c2:
        st.caption("Detections by Object Type")
        st.bar_chart(obj_series.value_counts())

st.subheader("Indexed Frames (Query by Object, Zone, or Time)")
f1, f2, f3, f4 = st.columns(4)
obj_q = f1.text_input("Object", placeholder="e.g. person, car, truck, tent")
zone_q = f2.text_input("Zone", placeholder="e.g. courtyard, road, main_gate")
t_from = f3.text_input("From (HH:MM)", placeholder="00:00")
t_to = f4.text_input("To (HH:MM)", placeholder="23:59")

filtered = agent.indexer.query_frames(
    object_filter=obj_q,
    zone_filter=zone_q,
    time_from=t_from,
    time_to=t_to,
)
st.dataframe(filtered, use_container_width=True)

if filtered:
    csv_data = pd.DataFrame(filtered).to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download Filtered Frames (CSV)",
        data=csv_data,
        file_name="drone_frames_filtered.csv",
        mime="text/csv",
    )

report_lines = [
    "DRONE SECURITY PATROL REPORT",
    "=" * 40,
    f"Summary: {agent.one_sentence_summary()}",
    f"Indexed Frames: {len(all_frames)} | Logs: {len(agent.logs)} | Alerts: {len(agent.alerts)}",
    "",
    "ALERTS",
    "-" * 40,
]
if agent.alerts:
    for alert in agent.alerts:
        report_lines.append(
            f"[{alert.severity}] {alert.timestamp} ({alert.zone}) - {alert.message} | Action: {alert.recommendation}"
        )
else:
    report_lines.append("No security alerts raised.")

report_lines.extend(["", "ACTIVITY LOGS", "-" * 40])
report_lines.extend(f"- {entry}" for entry in agent.logs)

report_bytes = "\n".join(report_lines).encode("utf-8")
st.download_button(
    "Download Patrol Report (TXT)",
    data=report_bytes,
    file_name="drone_patrol_report.txt",
    mime="text/plain",
)

st.divider()

st.subheader("Follow-Up Questions")
user_q = st.text_input(
    "Ask a question about this video/stream",
    placeholder="e.g., What objects were in the video? or How many times did the Ford F150 appear?",
)
if user_q:
    st.write(agent.answer_followup(user_q))