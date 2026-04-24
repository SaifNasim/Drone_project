import os
import time

import cv2

from config import OUTPUT_DIR
from services.counter import VehicleCounter
from services.detector import detect
from services.reporter import generate_report
from services.tracker import SimpleTracker


def _create_video_writer(output_path, fps, frame_size):
    for codec in ("avc1", "H264", "mp4v"):
        writer = cv2.VideoWriter(
            output_path,
            cv2.VideoWriter_fourcc(*codec),
            fps,
            frame_size,
        )
        if writer.isOpened():
            return writer, codec
        writer.release()

    raise ValueError("Could not create a video writer for the processed output")


def process_video(job_id, video_path, progress_callback=None, status_callback=None):
    start_time = time.time()

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Could not open video: {video_path}")

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    if fps <= 0:
        fps = 25.0

    output_path = os.path.join(OUTPUT_DIR, f"{job_id}.mp4")
    out, codec = _create_video_writer(output_path, fps, (width, height))

    line_y = height // 2
    tracker = SimpleTracker()
    counter = VehicleCounter(line_y=line_y)

    records = []
    detection_events = []
    recorded_track_ids = set()
    vehicle_type_breakdown = {}
    frame_id = 0
    summary = counter.summary()

    if status_callback:
        status_callback("Processing video frames...")

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        detections = detect(frame)
        tracks = tracker.update(detections)
        summary = counter.update(tracks, frame_id)

        for track in tracks:
            if track["missed_frames"] > 0:
                continue

            if track["is_confirmed"] and track["id"] not in recorded_track_ids:
                recorded_track_ids.add(track["id"])
                detection_events.append(
                    {
                        "track_id": track["id"],
                        "vehicle_type": track["class_name"],
                        "first_detected_frame": frame_id,
                        "first_detected_timestamp_seconds": round(frame_id / fps, 2),
                        "initial_confidence": round(track["confidence"], 4),
                    }
                )
                vehicle_type_breakdown[track["class_name"]] = (
                    vehicle_type_breakdown.get(track["class_name"], 0) + 1
                )

            x1, y1, x2, y2 = track["bbox"]
            cx, cy = track["center"]
            label = (
                f'ID {track["id"]} '
                f'{track["class_name"]} '
                f'{track["confidence"]:.2f}'
            )

            cv2.rectangle(frame, (x1, y1), (x2, y2), (255, 200, 0), 2)
            cv2.rectangle(
                frame,
                (x1, max(y1 - 25, 0)),
                (x1 + 220, y1),
                (255, 200, 0),
                -1,
            )
            cv2.putText(
                frame,
                label,
                (x1 + 5, max(y1 - 7, 15)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (20, 20, 20),
                2,
            )

            cv2.circle(frame, (cx, cy), 5, (0, 255, 0), -1)
            cv2.putText(
                frame,
                str(track["id"]),
                (cx, cy - 10),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                (0, 255, 0),
                2,
            )

            if len(track["history"]) > 1:
                for start_point, end_point in zip(track["history"], track["history"][1:]):
                    cv2.line(frame, start_point, end_point, (0, 180, 255), 2)

        cv2.line(frame, (0, line_y), (width, line_y), (0, 0, 255), 2)
        cv2.line(
            frame,
            (0, line_y - counter.band_height),
            (width, line_y - counter.band_height),
            (60, 60, 255),
            1,
        )
        cv2.line(
            frame,
            (0, line_y + counter.band_height),
            (width, line_y + counter.band_height),
            (60, 60, 255),
            1,
        )
        cv2.putText(
            frame,
            f'Approximate: {summary["approximate_total"]}',
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 255, 255),
            2,
        )
        cv2.putText(
            frame,
            f'Crossed: {summary["crossed_total"]}',
            (20, 75),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 255, 180),
            2,
        )
        cv2.putText(
            frame,
            f'Down: {summary["crossed_down_total"]}  Up: {summary["crossed_up_total"]}',
            (20, 110),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (255, 255, 255),
            2,
        )
        cv2.putText(
            frame,
            "Count zone",
            (20, max(line_y - counter.band_height - 10, 145)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (255, 255, 255),
            2,
        )

        records.append(
            {
                "frame": frame_id,
                "timestamp": round(frame_id / fps, 2),
                "approximate_vehicle_count_so_far": summary["approximate_total"],
                "crossed_vehicle_count_so_far": summary["crossed_total"],
                "crossed_down_vehicle_count_so_far": summary["crossed_down_total"],
                "crossed_up_vehicle_count_so_far": summary["crossed_up_total"],
                "active_tracks": sum(1 for track in tracks if track["missed_frames"] == 0),
            }
        )

        out.write(frame)
        frame_id += 1

        if progress_callback and total_frames > 0:
            progress_callback(min(int((frame_id / total_frames) * 100), 100))

    cap.release()
    out.release()

    duration = round(time.time() - start_time, 2)
    summary["vehicle_type_breakdown"] = dict(sorted(vehicle_type_breakdown.items()))
    if status_callback:
        status_callback("Generating CSV report...")
    report_path = generate_report(job_id, records, detection_events, summary, duration)

    return {
        "saved_output": output_path,
        "saved_report": report_path,
        "processing_time_seconds": duration,
        "approximate_vehicles": summary["approximate_total"],
        "crossed_down_vehicles": summary["crossed_down_total"],
        "crossed_up_vehicles": summary["crossed_up_total"],
        "crossed_vehicles": summary["crossed_total"],
        "vehicle_type_breakdown": summary["vehicle_type_breakdown"],
        "frames_processed": frame_id,
        "video_codec": codec,
    }
