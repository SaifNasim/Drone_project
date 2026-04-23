import pandas as pd
import os
from config import REPORT_DIR

def generate_report(job_id, records, total_count, duration):
    df = pd.DataFrame(records)

    file_path = os.path.join(REPORT_DIR, f"{job_id}.csv")

    df["total_count"] = total_count
    df["processing_time"] = duration

    df.to_csv(file_path, index=False)

    return file_path