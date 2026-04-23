const API = "http://127.0.0.1:8000";
let currentJobId = null;

document.getElementById("uploadBtn").addEventListener("click", uploadVideo);
document.getElementById("processBtn").addEventListener("click", processVideo);

async function uploadVideo() {
  const file = document.getElementById("videoInput").files[0];
  const uploadStatus = document.getElementById("uploadStatus");
  const processStatus = document.getElementById("processStatus");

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
  } catch (error) {
    uploadStatus.innerText = "Could not connect to server.";
  }
}

async function processVideo() {
  const processStatus = document.getElementById("processStatus");
  const resultsSection = document.getElementById("resultsSection");
  const vehicleCount = document.getElementById("vehicleCount");
  const processingTime = document.getElementById("processingTime");
  const processedVideo = document.getElementById("processedVideo");
  const downloadReport = document.getElementById("downloadReport");

  processStatus.innerText = "";

  if (!currentJobId) {
    processStatus.innerText = "Upload a video first.";
    return;
  }

  try {
    processStatus.innerText = "Processing...";

    const response = await fetch(`${API}/process-video/${currentJobId}`, {
      method: "POST"
    });

    const data = await response.json();

    if (!response.ok) {
      processStatus.innerText = data.error || "Processing failed.";
      return;
    }

    const details = data.details || {};
    const totalVehicles =
      data.total_vehicles ?? details.total_vehicles ?? 0;
    const duration =
      data.processing_time_seconds ?? details.processing_time_seconds ?? 0;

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
    if (vehicleCount) {
      vehicleCount.innerText = totalVehicles;
    }
    if (processingTime) {
      processingTime.innerText = `${duration} sec`;
    }
  } catch (error) {
    processStatus.innerText = "Could not connect to server.";
  }
}
