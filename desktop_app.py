import os
import shutil
import sys
import uuid

import cv2
from PySide6.QtCore import QObject, QThread, QTimer, Qt, Signal
from PySide6.QtGui import QAction, QImage, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from config import OUTPUT_DIR, REPORT_DIR, UPLOAD_DIR
from services.video_processor import process_video


VIDEO_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".mpeg", ".mpg", ".wmv"}


class ProcessingWorker(QObject):
    progress_changed = Signal(int)
    status_changed = Signal(str)
    upload_finished = Signal(dict)
    processing_finished = Signal(dict)
    error_occurred = Signal(str)
    finished = Signal()

    def __init__(self, mode, source_path=None, job_id=None):
        super().__init__()
        self.mode = mode
        self.source_path = source_path
        self.job_id = job_id

    def run(self):
        try:
            if self.mode == "upload":
                result = self._upload_file()
                self.upload_finished.emit(result)
            elif self.mode == "process":
                result = self._process_file()
                self.processing_finished.emit(result)
            else:
                raise ValueError(f"Unsupported worker mode: {self.mode}")
        except Exception as exc:
            self.error_occurred.emit(str(exc))
        finally:
            self.finished.emit()

    def _upload_file(self):
        if not self.source_path:
            raise ValueError("No source file selected.")

        extension = os.path.splitext(self.source_path)[1].lower()
        if extension not in VIDEO_EXTENSIONS:
            raise ValueError("Please select a valid video file.")

        if not os.path.exists(self.source_path):
            raise ValueError("Selected file does not exist.")

        self.status_changed.emit("Copying video to uploads...")
        self.progress_changed.emit(5)

        job_id = str(uuid.uuid4())
        upload_path = os.path.join(UPLOAD_DIR, f"{job_id}{extension}")
        shutil.copy2(self.source_path, upload_path)

        self.progress_changed.emit(100)
        self.status_changed.emit("Upload complete.")

        return {
            "job_id": job_id,
            "upload_path": upload_path,
            "source_path": self.source_path,
        }

    def _process_file(self):
        if not self.job_id:
            raise ValueError("No uploaded video is ready for processing.")

        upload_path = self._find_uploaded_file(self.job_id)
        if not upload_path:
            raise ValueError("Uploaded file could not be found in storage/uploads.")

        self.progress_changed.emit(0)
        self.status_changed.emit("Starting processing...")

        result = process_video(
            self.job_id,
            upload_path,
            progress_callback=self.progress_changed.emit,
            status_callback=self.status_changed.emit,
        )

        self.progress_changed.emit(100)
        self.status_changed.emit("Processing complete.")

        result["job_id"] = self.job_id
        return result

    def _find_uploaded_file(self, job_id):
        for name in os.listdir(UPLOAD_DIR):
            stem, _ = os.path.splitext(name)
            if stem == job_id:
                return os.path.join(UPLOAD_DIR, name)
        return None


class VideoPlaybackController(QObject):
    playback_error = Signal(str)

    def __init__(self, video_label, status_label):
        super().__init__()
        self.video_label = video_label
        self.status_label = status_label
        self.capture = None
        self.timer = QTimer()
        self.timer.timeout.connect(self._next_frame)
        self.current_video_path = None
        self.is_playing = False

    def load_video(self, video_path):
        self.stop()
        self.current_video_path = video_path

        self.capture = cv2.VideoCapture(video_path)
        if not self.capture.isOpened():
            self.capture = None
            self.playback_error.emit("Processed video could not be opened for playback.")
            return

        self._next_frame()
        self.status_label.setText("Processed video ready.")

    def play(self):
        if not self.capture and self.current_video_path:
            self.load_video(self.current_video_path)

        if not self.capture:
            self.playback_error.emit("No processed video is available yet.")
            return

        fps = self.capture.get(cv2.CAP_PROP_FPS)
        interval_ms = int(1000 / fps) if fps and fps > 0 else 40
        self.timer.start(max(interval_ms, 20))
        self.is_playing = True
        self.status_label.setText("Playback running.")

    def pause(self):
        self.timer.stop()
        self.is_playing = False
        if self.current_video_path:
            self.status_label.setText("Playback paused.")

    def stop(self):
        self.timer.stop()
        self.is_playing = False
        if self.capture:
            self.capture.release()
            self.capture = None

    def _next_frame(self):
        if not self.capture:
            return

        ret, frame = self.capture.read()
        if not ret:
            self.timer.stop()
            self.is_playing = False
            self.capture.set(cv2.CAP_PROP_POS_FRAMES, 0)
            self.status_label.setText("Playback finished. Press Play to replay.")
            ret, frame = self.capture.read()
            if not ret:
                return

        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        height, width, channel_count = frame.shape
        image = QImage(frame.data, width, height, channel_count * width, QImage.Format_RGB888)
        pixmap = QPixmap.fromImage(image).scaled(
            self.video_label.width(),
            self.video_label.height(),
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        self.video_label.setPixmap(pixmap)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Smart Drone Traffic Analyzer")
        self.resize(1200, 820)

        self.selected_video_path = None
        self.uploaded_job_id = None
        self.current_output_path = None
        self.worker_thread = None
        self.worker = None

        self._build_ui()
        self.playback = VideoPlaybackController(self.video_label, self.playback_status_label)
        self.playback.playback_error.connect(self.show_error)

    def _build_ui(self):
        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        root_layout = QVBoxLayout(central_widget)
        root_layout.setSpacing(16)

        title_label = QLabel("Smart Drone Traffic Analyzer")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("font-size: 28px; font-weight: 700;")
        root_layout.addWidget(title_label)

        content_layout = QHBoxLayout()
        content_layout.setSpacing(16)
        root_layout.addLayout(content_layout, stretch=1)

        controls_panel = QVBoxLayout()
        controls_panel.setSpacing(16)
        content_layout.addLayout(controls_panel, stretch=0)

        file_group = QGroupBox("Video Controls")
        file_layout = QVBoxLayout(file_group)

        self.file_label = QLabel("No file selected.")
        self.file_label.setWordWrap(True)
        self.select_button = QPushButton("Select Video")
        self.select_button.clicked.connect(self.select_video)
        self.upload_button = QPushButton("Upload to Storage")
        self.upload_button.clicked.connect(self.upload_video)
        self.process_button = QPushButton("Process Uploaded Video")
        self.process_button.clicked.connect(self.process_video)
        self.process_button.setEnabled(False)

        file_layout.addWidget(self.file_label)
        file_layout.addWidget(self.select_button)
        file_layout.addWidget(self.upload_button)
        file_layout.addWidget(self.process_button)
        controls_panel.addWidget(file_group)

        status_group = QGroupBox("Status")
        status_layout = QVBoxLayout(status_group)
        self.status_label = QLabel("Select a video to begin.")
        self.status_label.setWordWrap(True)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        status_layout.addWidget(self.status_label)
        status_layout.addWidget(self.progress_bar)
        controls_panel.addWidget(status_group)

        stats_group = QGroupBox("Analysis Summary")
        stats_layout = QFormLayout(stats_group)
        self.approximate_count_label = QLabel("0")
        self.crossed_total_label = QLabel("0")
        self.crossed_down_label = QLabel("0")
        self.crossed_up_label = QLabel("0")
        self.processing_time_label = QLabel("0 sec")
        self.frame_count_label = QLabel("0")
        self.report_path_label = QLabel("-")
        self.report_path_label.setWordWrap(True)

        stats_layout.addRow("Approximate Vehicles", self.approximate_count_label)
        stats_layout.addRow("Crossed Vehicles", self.crossed_total_label)
        stats_layout.addRow("Crossed Down", self.crossed_down_label)
        stats_layout.addRow("Crossed Up", self.crossed_up_label)
        stats_layout.addRow("Processing Time", self.processing_time_label)
        stats_layout.addRow("Frames Processed", self.frame_count_label)
        stats_layout.addRow("CSV Report", self.report_path_label)
        controls_panel.addWidget(stats_group)
        controls_panel.addStretch(1)

        viewer_group = QGroupBox("Processed Video Playback")
        viewer_layout = QVBoxLayout(viewer_group)
        self.video_label = QLabel("Processed video preview will appear here.")
        self.video_label.setAlignment(Qt.AlignCenter)
        self.video_label.setMinimumSize(720, 480)
        self.video_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.video_label.setStyleSheet(
            "background-color: #101828; color: #cbd5e1; border-radius: 12px; padding: 12px;"
        )

        playback_controls = QHBoxLayout()
        self.play_button = QPushButton("Play")
        self.pause_button = QPushButton("Pause")
        self.stop_button = QPushButton("Stop")
        self.play_button.clicked.connect(self.playback.play)
        self.pause_button.clicked.connect(self.playback.pause)
        self.stop_button.clicked.connect(self.playback.stop)
        self.play_button.setEnabled(False)
        self.pause_button.setEnabled(False)
        self.stop_button.setEnabled(False)
        playback_controls.addWidget(self.play_button)
        playback_controls.addWidget(self.pause_button)
        playback_controls.addWidget(self.stop_button)

        self.playback_status_label = QLabel("No processed video yet.")
        self.playback_status_label.setWordWrap(True)

        viewer_layout.addWidget(self.video_label, stretch=1)
        viewer_layout.addLayout(playback_controls)
        viewer_layout.addWidget(self.playback_status_label)
        content_layout.addWidget(viewer_group, stretch=1)

        menubar = self.menuBar()
        file_menu = menubar.addMenu("File")
        open_action = QAction("Select Video", self)
        open_action.triggered.connect(self.select_video)
        file_menu.addAction(open_action)

    def select_video(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select a video file",
            "",
            "Video Files (*.mp4 *.avi *.mov *.mkv *.mpeg *.mpg *.wmv);;All Files (*)",
        )
        if not file_path:
            return

        extension = os.path.splitext(file_path)[1].lower()
        if extension not in VIDEO_EXTENSIONS:
            self.show_error("Please choose a supported video file.")
            return

        self.selected_video_path = file_path
        self.uploaded_job_id = None
        self.current_output_path = None
        self.process_button.setEnabled(False)
        self.play_button.setEnabled(False)
        self.pause_button.setEnabled(False)
        self.stop_button.setEnabled(False)
        self.playback.stop()
        self.file_label.setText(file_path)
        self.status_label.setText("Video selected. Click 'Upload to Storage'.")
        self.playback_status_label.setText("No processed video yet.")
        self.video_label.setText("Processed video preview will appear here.")
        self.progress_bar.setValue(0)
        self._clear_stats()

    def upload_video(self):
        if not self.selected_video_path:
            self.show_error("Please select a video before uploading.")
            return

        self._start_worker("upload", source_path=self.selected_video_path)

    def process_video(self):
        if not self.uploaded_job_id:
            self.show_error("Upload a video before processing.")
            return

        self._start_worker("process", job_id=self.uploaded_job_id)

    def _start_worker(self, mode, source_path=None, job_id=None):
        self._set_busy(True)
        self.progress_bar.setValue(0)

        self.worker_thread = QThread()
        self.worker = ProcessingWorker(mode, source_path=source_path, job_id=job_id)
        self.worker.moveToThread(self.worker_thread)

        self.worker_thread.started.connect(self.worker.run)
        self.worker.progress_changed.connect(self.progress_bar.setValue)
        self.worker.status_changed.connect(self.status_label.setText)
        self.worker.upload_finished.connect(self._handle_upload_finished)
        self.worker.processing_finished.connect(self._handle_processing_finished)
        self.worker.error_occurred.connect(self._handle_worker_error)
        self.worker.finished.connect(self.worker_thread.quit)
        self.worker.finished.connect(self.worker.deleteLater)
        self.worker_thread.finished.connect(self.worker_thread.deleteLater)
        self.worker_thread.finished.connect(lambda: self._set_busy(False))
        self.worker_thread.finished.connect(self._clear_worker_references)
        self.worker_thread.start()

    def _handle_upload_finished(self, result):
        self.uploaded_job_id = result["job_id"]
        self.file_label.setText(result["upload_path"])
        self.status_label.setText(f'Upload complete. Job ID: {self.uploaded_job_id}')
        self.process_button.setEnabled(True)

    def _handle_processing_finished(self, result):
        self.current_output_path = result["saved_output"]
        self.approximate_count_label.setText(str(result["approximate_vehicles"]))
        self.crossed_total_label.setText(str(result["crossed_vehicles"]))
        self.crossed_down_label.setText(str(result["crossed_down_vehicles"]))
        self.crossed_up_label.setText(str(result["crossed_up_vehicles"]))
        self.processing_time_label.setText(f'{result["processing_time_seconds"]} sec')
        self.frame_count_label.setText(str(result["frames_processed"]))
        self.report_path_label.setText(result["saved_report"])
        self.playback.load_video(result["saved_output"])
        self.play_button.setEnabled(True)
        self.pause_button.setEnabled(True)
        self.stop_button.setEnabled(True)

    def _handle_worker_error(self, message):
        self.show_error(message)
        self.status_label.setText(message)

    def _set_busy(self, busy):
        self.select_button.setEnabled(not busy)
        self.upload_button.setEnabled(not busy)
        self.process_button.setEnabled(not busy and bool(self.uploaded_job_id))

    def _clear_worker_references(self):
        self.worker = None
        self.worker_thread = None

    def _clear_stats(self):
        self.approximate_count_label.setText("0")
        self.crossed_total_label.setText("0")
        self.crossed_down_label.setText("0")
        self.crossed_up_label.setText("0")
        self.processing_time_label.setText("0 sec")
        self.frame_count_label.setText("0")
        self.report_path_label.setText("-")

    def show_error(self, message):
        QMessageBox.critical(self, "Error", message)

    def closeEvent(self, event):
        self.playback.stop()
        super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
