from agent import DroneSecurityAgent
from simulator import SCENARIOS


def test_overhead_clip_indexed_and_queried():
    agent = DroneSecurityAgent()
    agent.run_stream(SCENARIOS["Overhead Property Gathering (drone_sample.mp4)"])

    assert len(agent.indexer.all_frames()) == 4
    assert len(agent.alerts) == 0
    car_frames = agent.indexer.query_frames(object_filter="car")
    assert len(car_frames) >= 2
    assert "person" in agent.answer_followup("What objects were in the video?").lower()


def test_midnight_loitering_and_truck_logging():
    agent = DroneSecurityAgent()
    agent.run_stream(SCENARIOS["Midnight Gate Loitering + Repeat Truck"])

    assert any("00:01" in a.message and a.severity == "HIGH" for a in agent.alerts)
    assert any("12:00" in log and "garage" in log.lower() for log in agent.logs)
    repeat_logs = [log for log in agent.logs if "12:00" in log]
    assert repeat_logs and "Seen #2 today" in repeat_logs[0]


def test_time_range_query_and_streak_reset():
    agent = DroneSecurityAgent()
    agent.run_stream([
        {
            "frame_number": 1,
            "timestamp": "08:05",
            "zone": "main_gate",
            "altitude_m": 20.0,
            "caption": "Person walking near main gate",
        },
        {
            "frame_number": 2,
            "timestamp": "08:10",
            "zone": "courtyard",
            "altitude_m": 20.0,
            "caption": "Empty courtyard view",
        },
        {
            "frame_number": 3,
            "timestamp": "14:20",
            "zone": "main_gate",
            "altitude_m": 20.0,
            "caption": "Person near main gate",
        },
    ])

    ranged = agent.indexer.query_frames(time_from="08:00", time_to="09:00")
    assert len(ranged) == 2
    assert agent.state["zone_person_streak"][("main_gate", "person")] == 1


def test_time_windowed_dwell_restricted_zone_and_low_altitude():
    agent = DroneSecurityAgent()
    agent.run_stream([
        {
            "frame_number": 1,
            "timestamp": "01:10",
            "zone": "perimeter_fence",
            "altitude_m": 12.0,
            "caption": "Person standing near perimeter fence",
        },
        {
            "frame_number": 2,
            "timestamp": "01:14",
            "zone": "perimeter_fence",
            "altitude_m": 18.0,
            "caption": "Person still near perimeter fence",
        },
    ])

    assert agent.state["person_dwell"]["elapsed_minutes"] == 4
    assert any("12.0m" in a.message and a.severity == "LOW" for a in agent.alerts)
    assert any("restricted zone 'perimeter_fence'" in a.message and a.severity == "HIGH" for a in agent.alerts)
    assert any("loitering in 'perimeter_fence'" in a.message and "~4 min" in a.message for a in agent.alerts)


def test_dwell_resets_after_gap_over_15_minutes():
    agent = DroneSecurityAgent()
    agent.run_stream([
        {
            "frame_number": 1,
            "timestamp": "10:00",
            "zone": "main_gate",
            "altitude_m": 25.0,
            "caption": "Person standing near main gate",
        },
        {
            "frame_number": 2,
            "timestamp": "10:20",
            "zone": "main_gate",
            "altitude_m": 25.0,
            "caption": "Person standing near main gate",
        },
    ])

    assert agent.state["person_dwell"]["start_ts"] == "10:20"
    assert agent.state["person_dwell"]["elapsed_minutes"] == 0
    assert agent.state["person_dwell"]["active"] is False
    assert not any("loitering" in a.message.lower() for a in agent.alerts)


def test_repeat_vehicle_cross_zone_log_and_followup():
    agent = DroneSecurityAgent()
    agent.run_stream([
        {
            "frame_number": 1,
            "timestamp": "09:15",
            "zone": "north_lot",
            "altitude_m": 30.0,
            "caption": "Blue Ford F150 parked in north lot",
        },
        {
            "frame_number": 2,
            "timestamp": "11:45",
            "zone": "loading_bay",
            "altitude_m": 28.0,
            "caption": "Blue Ford F150 at loading bay",
        },
    ])

    assert any("Seen #2 today" in log and "north_lot" in log for log in agent.logs)
    followup = agent.answer_followup("How many times did the Ford F150 appear?")
    assert "2" in followup