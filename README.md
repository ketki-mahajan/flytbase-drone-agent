# FlytBase Drone Agent

A Streamlit-based prototype for reviewing aerial property-monitoring video clips using OpenCV, Ultralytics YOLOv8s, ByteTrack, and pandas.

The application analyzes uploaded drone surveillance videos by sampling frames, detecting supported object classes, tracking objects across sampled frames, generating human-review prompts, displaying simulated drone telemetry, and exporting detection and tracking summaries as CSV files.

## Key Features

### 1. Video Input and Controls
- Upload MP4, MOV, AVI, and MKV video files.
- Configure the frame-sampling interval.
- Adjust the minimum detection confidence threshold.
- Select full-frame inference size: 640, 960, or 1280.
- Enable an optional four-tile zoomed vehicle-detection pass.

### 2. Object Detection
- Uses Ultralytics YOLOv8s for object detection.
- Uses OpenCV for video reading and frame sampling.
- Supports the following object classes:
  - Person
  - Bicycle
  - Car
  - Motorcycle
  - Bus
  - Truck
  - Umbrella

### 3. Object Tracking
- Uses ByteTrack to associate detections across sampled full frames.
- Assigns temporary tracking IDs to detected objects.
- Displays tracking summaries for review.
- Track IDs are intended for the current analysis session.

### 4. Supplemental Four-Tile Detection
- Divides video frames into four overlapping crop tiles.
- Performs an additional detection pass to help identify small vehicles in wide aerial shots.
- Labels supplemental detections as `Untracked`.
- Keeps supplemental detections separate from the main ByteTrack tracking results.

### 5. Security Review
- Displays analysis summary metrics.
- Generates a concise video summary.
- Shows annotated frame previews.
- Provides human-review prompts for flagged detections.
- Displays simulated drone telemetry.
- Supports searching and filtering detection records.

### 6. CSV Export
- Download detection records as CSV files.
- Export tracking summaries.
- Review analysis results outside the application.

## Technology Stack

| Technology | Purpose |
|---|---|
| Python | Main programming language |
| Streamlit | Interactive web application |
| OpenCV | Video processing and frame sampling |
| Ultralytics YOLOv8s | Object detection |
| ByteTrack | Object tracking |
| pandas | Data processing and tabular summaries |

## Repository Structure

```text
flytbase-drone-agent/
│
├── app.py              # Streamlit user interface
├── agent.py            # Object detection and tracking pipeline
├── video_extractor.py  # Video reading and frame sampling
├── indexer.py          # Detection indexing and track aggregation
├── rules.py            # Human-review alert and prompt rules
├── simulator.py        # Simulated drone telemetry generator
├── test_agent.py       # Tests for agent components
├── requirements.txt    # Python dependencies
├── README.md           # Project documentation
└── .gitignore          # Git ignored files
```

## Installation and Setup

### Prerequisites
- Python 3.11 recommended.
- Git installed on your system.
- Internet connection for installing dependencies and downloading model weights when required.

### Step 1: Clone the Repository

```bash
git clone https://github.com/ketki-mahajan/flytbase-drone-agent.git
```

### Step 2: Open the Project Folder

```bash
cd flytbase-drone-agent
```

### Step 3: Create a Virtual Environment

```bash
python -m venv .venv
```

### Step 4: Activate the Environment

**Windows:**

```bash
.venv\Scripts\activate
```

**macOS / Linux:**

```bash
source .venv/bin/activate
```

### Step 5: Install Dependencies

```bash
pip install -r requirements.txt
```

### Step 6: Run the Application

```bash
python -m streamlit run app.py
```

Open the following address in your browser:

```text
http://localhost:8501
```

## How to Use

1. Launch the Streamlit application.
2. Upload a supported drone surveillance video.
3. Configure the frame-sampling interval and confidence threshold.
4. Select the inference image size.
5. Optionally enable supplemental four-tile vehicle detection.
6. Run the video analysis.
7. Review detected objects and annotated frames.
8. Examine tracking summaries and human-review prompts.
9. Search or filter detection records.
10. Download the available CSV reports.

## Prototype Limitations

- Processes uploaded video files rather than live drone streams.
- Drone telemetry is simulated and is not connected to a physical drone.
- ByteTrack IDs are temporary and intended for the current analysis session.
- Supplemental four-tile detections are not assigned ByteTrack IDs.
- Detection performance may vary with video quality, lighting, object size, and camera angle.
- False positives and missed detections are possible.
- Human verification is required before taking security-related action.
- The prototype does not independently classify a detected person or object as a threat.

## Future Improvements

- Integration with live drone video streams.
- Real-time drone telemetry integration.
- Persistent database storage for historical events.
- Advanced event classification and alert prioritization.
- Geofencing and restricted-zone monitoring.
- Evaluation using labeled datasets and detection metrics.
- Enhanced reporting and dashboard capabilities.

## Project Objective

The FlytBase Drone Agent demonstrates how computer vision, object detection, object tracking, and an interactive review interface can support the analysis of aerial surveillance footage.

The prototype aims to help human reviewers organize video-analysis results and identify detections that may require further attention.

## Author

**Ketki Mahajan**

GitHub: https://github.com/ketki-mahajan

LinkedIn: https://linkedin.com/in/ketki-mahajan-3484973b
