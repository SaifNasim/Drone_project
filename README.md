# Smart Drone Traffic Analyzer

## Overview

This project is a vehicle analysis system built with a Python desktop GUI, a YOLO-based computer vision pipeline, and structured storage for uploaded and processed files. The system allows a user to select a drone video, copy it into project storage, process it in the background, visualize detections and tracks in a processed playback video, and export a CSV report of the analysis.

The main goal of the project is to:

- detect vehicles in a drone video
- track them across frames
- reduce double-counting by matching the same object over time
- count bidirectional line crossings
- keep an approximate count of unique vehicles seen in the scene

## Local Setup

### Prerequisites

Install the following before running the project:

- Python 3.10 or newer
- `pip`
- a virtual environment tool such as `venv`
- Windows is the current tested environment for this project

Project dependencies from `requirements.txt`:

- `PySide6`
- `fastapi`
- `uvicorn`
- `python-multipart`
- `opencv-python`
- `ultralytics`
- `numpy`
- `pandas`
- `filterpy`
- `scikit-learn`
- `lap`
- `jinja2`

### Step-by-Step Setup

1. Clone or download the project into a local folder.
2. Open a terminal in the project root.
3. Create a virtual environment.

```bash
python -m venv .venv
```

4. Activate the virtual environment.

On Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

On Windows Command Prompt:

```cmd
.venv\Scripts\activate
```

5. Install dependencies.

```bash
pip install -r requirements.txt
```

6. Make sure the YOLO model file `yolov8n.pt` is present in the project root.
7. Run the desktop application.

```bash
python desktop_app.py
```

8. Select a local video file from the GUI.
9. Click `Upload`.
10. Click `Process`.

### Optional API Mode

The project also includes a FastAPI-based interface. If you want to run the API layer separately:

```bash
uvicorn main:app --reload
```

This mode serves the older web interface and API endpoints, but the primary submission workflow is the PySide6 desktop GUI.

## Problem The System Solves

The core task is not only to detect vehicles, but to count them in a way that is more reliable than frame-by-frame object detection alone.

A plain detector can detect the same car in many frames, which would cause repeated counting if detections were treated independently. To solve that, this project adds a tracking layer that tries to preserve a unique object identity across frames. Once a vehicle is matched to the same track ID, the system can:

- treat it as one unique vehicle
- determine whether it crossed the counting zone
- avoid counting that same tracked vehicle again and again

## System Architecture

The system is divided into four layers:

1. Desktop GUI
2. Backend API
3. Computer Vision Services
4. Output and Reporting

### 1. Desktop GUI

The desktop interface is built with:

- `desktop_app.py`
- `PySide6`
- `QThread` worker execution

Responsibilities:

- allow the user to select a local video file
- validate basic file errors such as unsupported non-video uploads
- copy the selected file into project storage
- trigger processing in a background worker thread
- keep the UI responsive during long-running processing
- display processed playback video
- show analysis statistics
- expose the generated CSV report path

The desktop app uses a two-step interaction:

- `Upload`: saves the raw video into the backend storage
- `Process`: runs the analysis pipeline on the uploaded file

This is useful because upload and processing are separated cleanly.

#### Concurrency and UI State

The GUI uses a worker object moved into a `QThread` so that video copying and frame-by-frame processing do not block the main UI thread.

This means:

- the window stays responsive during upload and processing
- progress updates can be shown in a progress bar
- status messages are updated from worker signals
- buttons can be disabled while work is running to avoid invalid UI states

Basic UI error handling is also included:

- no file selected
- unsupported file extension
- missing uploaded file
- processing exceptions
- playback load errors

#### GUI-to-Processing Communication

The desktop app does not send work through HTTP during the main desktop workflow. Instead, it directly calls the project services inside a background worker thread.

The data flow is:

1. the GUI selects a local file
2. the upload worker copies the file into `storage/uploads`
3. the GUI stores the generated `job_id`
4. the processing worker calls `process_video(...)`
5. progress and status messages are emitted back to the GUI through Qt signals
6. the GUI updates labels, the progress bar, and playback controls

This architecture keeps the user interface responsive while still reusing the same storage layout and CV pipeline.

### 2. Backend API

The backend/API layer is still available and starts from:

- `main.py`

Main responsibilities:

- serve the frontend at `/`
- serve frontend static assets at `/static`
- expose upload and process endpoints
- serve processed video and CSV output files

Important route logic is in:

- `routes/video_routes.py`

Main API endpoints:

- `POST /upload-video`
- `POST /process-video/{job_id}`
- `GET /outputs/{job_id}.mp4`
- `GET /reports/{job_id}.csv`

### 3. Computer Vision Services

The main CV logic is inside:

- `services/detector.py`
- `services/tracker.py`
- `services/counter.py`
- `services/video_processor.py`
- `services/reporter.py`

These files together implement the complete analysis pipeline.

### 4. Output and Reporting

Processed artifacts are written into the `storage` directory:

- `storage/uploads`: uploaded raw input videos
- `storage/outputs`: annotated processed videos
- `storage/reports`: generated CSV reports

This separation makes the pipeline easier to debug and keeps each stage of the program organized.

## End-to-End Pipeline

The full pipeline works like this:

### Step 1. Select and Upload

The user opens the desktop GUI and selects a local video file.

The upload action:

- validates that the selected file looks like a supported video
- generates a unique `job_id`
- copies the selected file into `storage/uploads`
- updates the GUI state so processing becomes available

### Step 2. Process

When the user clicks `Process`, the desktop app starts a worker thread and passes the uploaded file into:

- `services/video_processor.py`

### Step 3. Frame-by-Frame Analysis

For each frame in the uploaded video, the processor performs:

1. read frame from the video
2. detect vehicles using YOLO
3. match detections to persistent tracks
4. update vehicle metrics and counting logic
5. draw annotations on the frame
6. write the frame into the processed output video
7. store per-frame summary data for the CSV report

### Step 4. Output Generation

After processing finishes, the pipeline creates:

- an annotated processed video in `storage/outputs`
- a CSV report in `storage/reports`

The desktop GUI then:

- shows the processed video
- shows the computed metrics
- exposes the generated CSV report path

### Architecture Summary

In practical terms, the project uses this architecture:

- `desktop_app.py` manages UI state, file selection, progress updates, and playback
- `QThread` isolates long-running upload and processing tasks from the main GUI thread
- `services/video_processor.py` orchestrates per-frame CV work
- `services/detector.py` performs YOLO inference
- `services/tracker.py` preserves object identity across frames
- `services/counter.py` converts tracked object motion into vehicle metrics
- `services/reporter.py` writes the final CSV report
- `config.py` centralizes storage path configuration

## Detection Logic

Vehicle detection is implemented in:

- `services/detector.py`

The project uses:

- `YOLO("yolov8n.pt")`

For each frame, the detector returns:

- a bounding box
- a confidence score
- a class ID
- a class label

The detector currently includes the COCO vehicle classes:

- bicycle
- car
- motorcycle
- airplane
- bus
- train
- truck
- boat

The confidence value shown on screen, such as `0.90`, means how confident the model is that the detected object belongs to the predicted class in that frame.

## Tracking Logic

Tracking is implemented in:

- `services/tracker.py`

The tracker is responsible for matching detected vehicles across frames so that one real-world vehicle keeps the same track ID as it moves through the scene.

The current implementation is a custom multi-object tracker that combines a strict previous-frame overlap rule with a Kalman-filter-based fallback stage. It combines:

- direct previous-frame bounding-box matching with a `60%` overlap rule
- motion prediction with `filterpy.KalmanFilter`
- track-to-detection assignment with `lap`
- IoU overlap
- center-distance gating
- class-aware matching
- track persistence through missed frames

### Why This Tracking Method Was Chosen

The main requirement is not only to detect vehicles, but to prevent double-counting when:

- a vehicle slows down
- a vehicle stops near the counting line
- a detection disappears briefly
- a vehicle is partially occluded

A Kalman-filter-based tracker was chosen because it provides:

- motion prediction when detections are noisy
- more stable object identity than frame-by-frame matching
- a practical custom implementation without requiring a full DeepSORT or ByteTrack integration

The additional `60%` overlap rule was added because if a vehicle's current bounding box overlaps the previous tracked box strongly enough, it is usually safest to keep the same ID immediately and avoid duplicate counting.

Each track stores:

- `id`
- current bounding box
- current center point
- previous center point
- velocity
- class label
- confidence
- number of hits
- missed frame count
- short position history

The tracker uses several signals to match new detections to existing tracks:

- previous-frame overlap matching at `>= 60%`
- predicted object motion from the Kalman filter
- box overlap (IoU)
- center distance
- class consistency

If a track is not detected for a few frames, it is not removed immediately. This helps the system survive short occlusions, such as when a vehicle is partly hidden or detection flickers temporarily.

## Counting Logic

Counting is implemented in:

- `services/counter.py`

The system now focuses on approximate unique vehicles and bidirectional crossing counts.

### 1. Approximate Vehicles

This is the number of unique confirmed tracked vehicles seen in the scene.

It is an approximate unique count based on stable tracked IDs, whether or not the vehicles cross the counting line.

### 2. Bidirectional Confident Line Cross

This is the stricter crossing count. A tracked vehicle contributes to the line-cross metrics only when its tracked position moves through the red counting band.

The system keeps:

- `cross_down_total`: crossings from above the band to below it
- `cross_up_total`: crossings from below the band to above it
- `line_cross_total`: total of both directions

This separates:

- vehicles merely seen in the video
- vehicles actually passing through the counting zone

## Edge Cases and Double-Counting Strategy

The main edge cases considered during development are:

- a vehicle moving slowly near the counting line
- a vehicle briefly disappearing behind another object or obstacle
- a vehicle traveling in opposite directions through the scene
- a vehicle being detected in many consecutive frames

### How Double-Counting Is Reduced

Double-counting is reduced through identity tracking rather than counting raw detections.

The logic is:

1. detect vehicles in every frame
2. first try direct previous-frame box matching with the `60%` overlap rule
3. predict each remaining existing track forward using the Kalman filter
4. match current detections to predicted tracks
5. preserve the same ID if the match is valid
6. count crossings using track IDs, not raw detector outputs
7. allow separate `cross_down` and `cross_up` events

This prevents one real vehicle from being counted once per frame.

### How Slowdowns and Stops Are Handled

Slow or paused vehicles are handled mainly through identity preservation rather than through a separate moving/static classification layer.

The important part is that:

- if the box still overlaps strongly with the previous frame, the same ID is reused
- if overlap is not enough, the Kalman-based tracker can still preserve the same track through short motion changes or short detection gaps

This avoids creating a new vehicle identity just because the vehicle slowed down or paused.

### How Temporary Occlusions Are Handled

Tracks are not deleted immediately after one missing detection.

Instead:

- each track keeps a missed-frame count
- the tracker predicts forward during short detection gaps
- if the object reappears within the allowed missed-frame window, the same track can continue

This improves stability when a vehicle is briefly hidden by another object or by scene clutter.

### How Bidirectional Traffic Is Handled

The system supports both directions of travel:

- `cross_down_total`
- `cross_up_total`

This means:

- a vehicle crossing from top to bottom increments the downward count
- a vehicle crossing from bottom to top increments the upward count
- total crossing count is the sum of both

This is important because unique vehicle count and crossing-event count are not the same thing.

The current solution is much stronger than raw frame counting and closer to a real tracking system than the original heuristic matcher. It is still a custom implementation, so extremely crowded scenes or long occlusions can still cause ID switches, but it is better suited for slowdowns, pauses, and short occlusions than a simple nearest-neighbor tracker.

## Visualization in the Processed Video

The processed playback video contains visual overlays that help explain the result:

- bounding boxes around detected vehicles
- class labels such as `car`, `bus`, or `truck`
- confidence scores such as `0.90`
- a center dot for each tracked object
- object IDs
- short track trails
- the red counting line
- the count band around the line
- overlay totals for approximate count, total crossed count, downward crossings, and upward crossings

This processed video is useful both for demonstration and for debugging the logic.

## Reporting

CSV reporting is implemented in:

- `services/reporter.py`

The report stores frame-level and summary-level information, including:

- frame index
- timestamp
- approximate total so far
- crossed total so far
- downward crossings so far
- upward crossings so far
- active tracks
- final summary values
- processing time

This makes the result easier to review and reproduce.

## Files and Responsibilities

### Backend

- `main.py`: FastAPI app setup and frontend serving
- `routes/video_routes.py`: upload, processing, output, and report routes
- `config.py`: storage directory configuration

### CV Services

- `services/detector.py`: YOLO-based vehicle detection
- `services/tracker.py`: overlap-first plus Kalman-based persistent multi-object tracking
- `services/counter.py`: approximate unique count and bidirectional line-cross counting
- `services/video_processor.py`: full frame-by-frame analysis loop
- `services/reporter.py`: CSV report generation

### Desktop GUI

- `desktop_app.py`: PySide6 desktop interface, QThread workers, progress bar, status updates, playback controls

## Current Strengths

- clear end-to-end pipeline from upload to report
- structured storage system
- annotated processed playback video
- tracking-based counting instead of raw frame counting
- `60%` previous-frame overlap protection against duplicate IDs
- Kalman-based track prediction with assignment fallback
- separate approximate count and confident bidirectional crossing counts
- desktop GUI with worker-threaded processing

## Current Limitations

- counting quality still depends on the quality of detection and tracking
- heavy occlusion or crowded scenes can still cause ID switches
- the detector is limited to the classes supported by the base YOLO model
- the custom tracker is still lighter than full DeepSORT or ByteTrack pipelines
- desktop playback quality depends on the generated video codec and local environment

## Engineering Assumptions

The following engineering assumptions were made during development:

- the input is a road-scene video where vehicles are visible enough for YOLO detection
- `yolov8n.pt` provides acceptable speed/accuracy tradeoff for local execution
- unique vehicle estimation is based on stable tracked IDs, not manual labeling
- line crossing is a useful event definition for traffic flow analysis
- the red counting line is placed approximately in the middle of the frame by default
- short occlusions can be handled by temporary track persistence, but long full occlusions may still break identity continuity
- if a current bounding box overlaps the previous tracked box by at least `60%`, it is assumed to be the same vehicle
- the desktop GUI is the main submission interface, while FastAPI remains as an optional secondary interface
- the CSV report is the required structured output format, though Excel export could be added later if needed
- supported vehicle types are limited to the base COCO classes recognized by the loaded YOLO model
- codec support for playback may vary by machine, so generated output correctness is more reliable than in-app video playback on every environment

## How to Run

Install dependencies from `requirements.txt`, then run the desktop app from the project root:

```bash
python desktop_app.py
```

The existing FastAPI version can still be run separately if needed:

```bash
uvicorn main:app --reload
```

## Example Workflow

1. Open the desktop app
2. Select a drone video
3. Click `Upload`
4. Wait for the upload to complete
5. Click `Process`
6. View the annotated processed video
7. Review approximate count and bidirectional crossing counts in the GUI
8. Open the generated CSV report path if needed

## Summary

This project solves the vehicle analysis task by combining:

- object detection
- overlap-first plus Kalman-based multi-object tracking
- bidirectional line-based event counting
- unique scene-level vehicle estimation
- annotated video output
- CSV reporting

The system is designed to be explainable, easy to demonstrate, and structured around a clean pipeline from input video to processed visual and numerical outputs.
