const API = "http://127.0.0.1:8000";
let currentJobId = null;

document.getElementById("uploadBtn").addEventListener("click", uploadVideo);
document.getElementById("processBtn").addEventListener("click", processVideo);

async function uploadVideo() {
  const file = document.getElementById("videoInput").files[0];
  const uploadStatus = document.getElementById("uploadStatus");
  const processStatus = document.getElementById("processStatus");
  const uploadButton = document.getElementById("uploadBtn");
  const processButton = document.getElementById("processBtn");

  uploadStatus.innerText = "";
  processStatus.innerText = "";

  if (!file) {
    uploadStatus.innerText = "Please select a video first.";
    return;
  }

  if (!file.name.toLowerCase().endsWith(".mp4")) {
    uploadStatus.innerText = "Only MP4 files are allowed.";
    return;
  }

  const formData = new FormData();
  formData.append("file", file);

  try {
    uploadStatus.innerText = "Uploading...";
    uploadButton.disabled = true;
    processButton.disabled = true;

    const response = await fetch(`${API}/upload-video`, {
      method: "POST",
      body: formData
    });

    const data = await response.json();

    if (!response.ok) {
      uploadStatus.innerText = data.error || "Upload failed.";
      return;
    }

    currentJobId = data.job_id;
    uploadStatus.innerText = `Uploaded successfully. Job ID: ${currentJobId}`;
    processStatus.innerText = "Ready to process the uploaded file.";
    processButton.disabled = false;
  } catch (error) {
    uploadStatus.innerText = "Could not connect to server.";
  } finally {
    uploadButton.disabled = false;
  }
}

async function processVideo() {
  const processStatus = document.getElementById("processStatus");
  const resultsSection = document.getElementById("resultsSection");
  const approximateVehicleCount = document.getElementById("approximateVehicleCount");
  const crossedVehicleCount = document.getElementById("crossedVehicleCount");
  const crossedDownCount = document.getElementById("crossedDownCount");
  const crossedUpCount = document.getElementById("crossedUpCount");
  const processingTime = document.getElementById("processingTime");
  const frameCount = document.getElementById("frameCount");
  const processedVideo = document.getElementById("processedVideo");
  const downloadReport = document.getElementById("downloadReport");
  const processButton = document.getElementById("processBtn");

  processStatus.innerText = "";

  if (!currentJobId) {
    processStatus.innerText = "Upload a video first.";
    return;
  }

  try {
    processStatus.innerText = "Processing...";
    processButton.disabled = true;

    const response = await fetch(`${API}/process-video/${currentJobId}`, {
      method: "POST"
    });

    const data = await response.json();

    if (!response.ok) {
      processStatus.innerText = data.error || "Processing failed.";
      return;
    }

    const details = data.details || {};
    const approximateVehicles =
      data.approximate_vehicles ?? details.approximate_vehicles ?? 0;
    const crossedVehicles =
      data.crossed_vehicles ?? details.crossed_vehicles ?? 0;
    const crossedDownVehicles =
      data.crossed_down_vehicles ?? details.crossed_down_vehicles ?? 0;
    const crossedUpVehicles =
      data.crossed_up_vehicles ?? details.crossed_up_vehicles ?? 0;
    const duration =
      data.processing_time_seconds ?? details.processing_time_seconds ?? 0;
    const framesProcessed =
      data.frames_processed ?? details.frames_processed ?? 0;

    processStatus.innerText = "Processing complete.";

    resultsSection.classList.remove("hidden");
    processedVideo.onerror = () => {
      processStatus.innerText =
        "The processed file was created, but this browser could not play it. Open the video URL directly or switch to an H.264-capable codec.";
    };
    processedVideo.onloadeddata = () => {
      processStatus.innerText = "Processing complete. Playback is ready.";
    };
    processedVideo.src = `${API}${data.output_video}?t=${Date.now()}`;
    processedVideo.load();
    downloadReport.href = `${API}${data.report_file}`;
    if (approximateVehicleCount) {
      approximateVehicleCount.innerText = approximateVehicles;
    }
    if (crossedVehicleCount) {
      crossedVehicleCount.innerText = crossedVehicles;
    }
    if (crossedDownCount) {
      crossedDownCount.innerText = crossedDownVehicles;
    }
    if (crossedUpCount) {
      crossedUpCount.innerText = crossedUpVehicles;
    }
    if (processingTime) {
      processingTime.innerText = `${duration} sec`;
    }
    if (frameCount) {
      frameCount.innerText = framesProcessed;
    }
  } catch (error) {
    processStatus.innerText = "Could not connect to server.";
  } finally {
    processButton.disabled = false;
  }
}
