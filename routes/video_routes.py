import os
import shutil
import uuid
from fastapi import APIRouter, File, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from config import UPLOAD_DIR, OUTPUT_DIR, REPORT_DIR
from services.video_processor import process_video

router = APIRouter()

uploaded_jobs = {}


@router.post("/upload-video")
async def upload_video(file: UploadFile = File(...)):
    if not file.filename:
        return JSONResponse(status_code=400, content={"error": "No file selected"})

    if not file.filename.lower().endswith(".mp4"):
        return JSONResponse(status_code=400, content={"error": "Only mp4 files are allowed"})

    job_id = str(uuid.uuid4())
    upload_path = os.path.join(UPLOAD_DIR, f"{job_id}.mp4")

    with open(upload_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    uploaded_jobs[job_id] = upload_path

    return {
        "message": "Upload successful",
        "job_id": job_id,
        "upload_path": upload_path
    }


@router.post("/process-video/{job_id}")
def process_uploaded_video(job_id: str):
    upload_path = os.path.join(UPLOAD_DIR, f"{job_id}.mp4")

    if not os.path.exists(upload_path):
        return JSONResponse(status_code=404, content={"error": "Uploaded file not found"})

    try:
        result = process_video(job_id, upload_path)
    except Exception as exc:
        return JSONResponse(status_code=500, content={"error": str(exc)})

    return {
        "message": "Processing complete",
        "job_id": job_id,
        "output_video": f"/outputs/{job_id}.mp4",
        "report_file": f"/reports/{job_id}.csv",
        "approximate_vehicles": result["approximate_vehicles"],
        "crossed_down_vehicles": result["crossed_down_vehicles"],
        "crossed_up_vehicles": result["crossed_up_vehicles"],
        "crossed_vehicles": result["crossed_vehicles"],
        "vehicle_type_breakdown": result["vehicle_type_breakdown"],
        "processing_time_seconds": result["processing_time_seconds"],
        "frames_processed": result["frames_processed"],
        "details": result
    }


@router.get("/outputs/{job_id}.mp4")
def get_output_video(job_id: str):
    file_path = os.path.join(OUTPUT_DIR, f"{job_id}.mp4")
    if not os.path.exists(file_path):
        return JSONResponse(status_code=404, content={"error": "Output video not found"})
    return FileResponse(file_path, media_type="video/mp4")


@router.get("/reports/{job_id}.csv")
def get_report(job_id: str):
    file_path = os.path.join(REPORT_DIR, f"{job_id}.csv")
    if not os.path.exists(file_path):
        return JSONResponse(status_code=404, content={"error": "Report not found"})
    return FileResponse(file_path, media_type="text/csv", filename=f"{job_id}.csv")
