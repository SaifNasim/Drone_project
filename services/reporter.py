import pandas as pd
import os
from config import REPORT_DIR

def generate_report(job_id, records, detection_events, summary, duration):
    del records

    file_path = os.path.join(REPORT_DIR, f"{job_id}.csv")

    if detection_events:
        df = pd.DataFrame(detection_events)
    else:
        df = pd.DataFrame(
            [
                {
                    "track_id": "",
                    "vehicle_type": "",
                    "first_detected_frame": "",
                    "first_detected_timestamp_seconds": "",
                    "initial_confidence": "",
                }
            ]
        )

    df.insert(0, "job_id", job_id)
    df["approximate_vehicle_count"] = summary["approximate_total"]
    df["crossed_vehicle_count"] = summary["crossed_total"]
    df["crossed_down_vehicle_count"] = summary["crossed_down_total"]
    df["crossed_up_vehicle_count"] = summary["crossed_up_total"]
    df["processing_duration_seconds"] = duration
    df["vehicle_type_breakdown"] = ", ".join(
        f"{vehicle_type}:{count}"
        for vehicle_type, count in summary["vehicle_type_breakdown"].items()
    )

    for vehicle_type, count in summary["vehicle_type_breakdown"].items():
        column_name = f'type_count_{vehicle_type.lower().replace(" ", "_")}'
        df[column_name] = count

    df.to_csv(file_path, index=False)

    return file_path
