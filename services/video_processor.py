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


def process_video(job_id, video_path):
    start_time = time.time()

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Could not open video: {video_path}")

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)

    if fps <= 0:
        fps = 25.0

    output_path = os.path.join(OUTPUT_DIR, f"{job_id}.mp4")
    out, codec = _create_video_writer(output_path, fps, (width, height))

    line_y = height // 2
    tracker = SimpleTracker()
    counter = VehicleCounter(line_y=line_y)

    records = []
    frame_id = 0
    total = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        detections = detect(frame)
        tracks = tracker.update(detections)
        total = counter.update(tracks)

        for track in tracks:
            if track["missed_frames"] > 0:
                continue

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
            f"Vehicles: {total}",
            (20, 40),
            cv2.FONT_HERSHEY_SIMPLEX,
            1,
            (0, 255, 255),
            2,
        )

        records.append(
            {
                "frame": frame_id,
                "timestamp": round(frame_id / fps, 2),
                "total_so_far": total,
            }
        )

        out.write(frame)
        frame_id += 1

    cap.release()
    out.release()

    duration = round(time.time() - start_time, 2)
    report_path = generate_report(job_id, records, total, duration)

    return {
        "saved_output": output_path,
        "saved_report": report_path,
        "processing_time_seconds": duration,
        "total_vehicles": total,
        "video_codec": codec,
    }
