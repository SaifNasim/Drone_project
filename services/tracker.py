from filterpy.kalman import KalmanFilter
import lap
import numpy as np


def _bbox_to_measurement(bbox):
    x1, y1, x2, y2 = bbox
    width = max(1.0, float(x2 - x1))
    height = max(1.0, float(y2 - y1))
    center_x = float(x1 + x2) / 2.0
    center_y = float(y1 + y2) / 2.0
    return np.array([center_x, center_y, width, height], dtype=float)


def _measurement_to_bbox(measurement):
    center_x, center_y, width, height = measurement
    half_width = width / 2.0
    half_height = height / 2.0
    return [
        int(round(center_x - half_width)),
        int(round(center_y - half_height)),
        int(round(center_x + half_width)),
        int(round(center_y + half_height)),
    ]


def _bbox_center(bbox):
    x1, y1, x2, y2 = bbox
    return ((x1 + x2) // 2, (y1 + y2) // 2)


def _iou(box_a, box_b):
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b

    inter_x1 = max(ax1, bx1)
    inter_y1 = max(ay1, by1)
    inter_x2 = min(ax2, bx2)
    inter_y2 = min(ay2, by2)

    inter_width = max(0, inter_x2 - inter_x1)
    inter_height = max(0, inter_y2 - inter_y1)
    inter_area = inter_width * inter_height

    area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
    area_b = max(0, bx2 - bx1) * max(0, by2 - by1)
    union_area = area_a + area_b - inter_area

    if union_area <= 0:
        return 0.0
    return inter_area / union_area


def _overlap_ratio(box_a, box_b):
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b

    inter_x1 = max(ax1, bx1)
    inter_y1 = max(ay1, by1)
    inter_x2 = min(ax2, bx2)
    inter_y2 = min(ay2, by2)

    inter_width = max(0, inter_x2 - inter_x1)
    inter_height = max(0, inter_y2 - inter_y1)
    inter_area = inter_width * inter_height

    area_a = max(0, ax2 - ax1) * max(0, ay2 - ay1)
    area_b = max(0, bx2 - bx1) * max(0, by2 - by1)
    denominator = max(1, min(area_a, area_b))
    return inter_area / denominator


def _center_distance(box_a, box_b):
    ax, ay = _bbox_center(box_a)
    bx, by = _bbox_center(box_b)
    dx = ax - bx
    dy = ay - by
    return float((dx * dx + dy * dy) ** 0.5)


class _KalmanTrack:
    def __init__(self, track_id, detection):
        self.id = track_id
        self.class_id = detection["class_id"]
        self.class_name = detection["class_name"]
        self.confidence = detection["confidence"]
        self.hits = 1
        self.age = 1
        self.time_since_update = 0
        self.is_confirmed = False
        self.history = []
        self.last_observed_bbox = detection["bbox"][:]

        measurement = _bbox_to_measurement(detection["bbox"])

        self.kf = KalmanFilter(dim_x=8, dim_z=4)
        self.kf.F = np.array(
            [
                [1, 0, 0, 0, 1, 0, 0, 0],
                [0, 1, 0, 0, 0, 1, 0, 0],
                [0, 0, 1, 0, 0, 0, 1, 0],
                [0, 0, 0, 1, 0, 0, 0, 1],
                [0, 0, 0, 0, 1, 0, 0, 0],
                [0, 0, 0, 0, 0, 1, 0, 0],
                [0, 0, 0, 0, 0, 0, 1, 0],
                [0, 0, 0, 0, 0, 0, 0, 1],
            ],
            dtype=float,
        )
        self.kf.H = np.array(
            [
                [1, 0, 0, 0, 0, 0, 0, 0],
                [0, 1, 0, 0, 0, 0, 0, 0],
                [0, 0, 1, 0, 0, 0, 0, 0],
                [0, 0, 0, 1, 0, 0, 0, 0],
            ],
            dtype=float,
        )
        self.kf.R *= 8.0
        self.kf.P *= 20.0
        self.kf.Q *= 0.05
        self.kf.x[:4] = measurement.reshape((4, 1))

        self.bbox = detection["bbox"]
        self.center = _bbox_center(self.bbox)
        self.previous_center = self.center
        self.velocity = (0, 0)
        self.history = [self.center]

    def predict(self):
        self.previous_center = self.center
        self.kf.predict()
        predicted_measurement = self.kf.x[:4].reshape(-1)
        predicted_measurement[2] = max(1.0, predicted_measurement[2])
        predicted_measurement[3] = max(1.0, predicted_measurement[3])
        self.bbox = _measurement_to_bbox(predicted_measurement)
        self.center = _bbox_center(self.bbox)
        self.age += 1
        self.time_since_update += 1

    def update(self, detection):
        old_center = self.center
        measurement = _bbox_to_measurement(detection["bbox"])
        self.kf.update(measurement)

        filtered_measurement = self.kf.x[:4].reshape(-1)
        filtered_measurement[2] = max(1.0, filtered_measurement[2])
        filtered_measurement[3] = max(1.0, filtered_measurement[3])
        self.bbox = _measurement_to_bbox(filtered_measurement)
        self.last_observed_bbox = detection["bbox"][:]
        self.center = _bbox_center(self.bbox)
        self.previous_center = old_center
        self.velocity = (
            self.center[0] - old_center[0],
            self.center[1] - old_center[1],
        )
        self.class_id = detection["class_id"]
        self.class_name = detection["class_name"]
        self.confidence = detection["confidence"]
        self.hits += 1
        self.time_since_update = 0
        self.history.append(self.center)
        self.history = self.history[-25:]

    def to_dict(self, min_hits):
        self.is_confirmed = self.hits >= min_hits
        return {
            "id": self.id,
            "bbox": self.bbox,
            "center": self.center,
            "previous_center": self.previous_center,
            "velocity": self.velocity,
            "class_id": self.class_id,
            "class_name": self.class_name,
            "confidence": self.confidence,
            "age": self.age,
            "hits": self.hits,
            "missed_frames": self.time_since_update,
            "is_confirmed": self.is_confirmed,
            "history": self.history[:],
        }


class SimpleTracker:
    def __init__(
        self,
        max_missed=20,
        min_hits=3,
        min_iou=0.15,
        max_center_distance=180.0,
        duplicate_overlap_threshold=0.60,
    ):
        self.next_id = 0
        self.tracks = []
        self.max_missed = max_missed
        self.min_hits = min_hits
        self.min_iou = min_iou
        self.max_center_distance = max_center_distance
        self.duplicate_overlap_threshold = duplicate_overlap_threshold

    def _make_track(self, detection):
        track = _KalmanTrack(self.next_id, detection)
        self.tracks.append(track)
        self.next_id += 1

    def _association_cost(self, track, detection):
        if detection["class_id"] != track.class_id:
            return 1e6

        iou_value = _iou(track.bbox, detection["bbox"])
        center_distance = _center_distance(track.bbox, detection["bbox"])

        if iou_value < self.min_iou and center_distance > self.max_center_distance:
            return 1e6

        return (1.0 - iou_value) + (center_distance / self.max_center_distance)

    def _match_by_previous_frame_overlap(self, detections):
        if not self.tracks or not detections:
            return [], set(range(len(detections)))

        candidate_pairs = []
        for track_index, track in enumerate(self.tracks):
            if track.time_since_update > 1:
                continue

            previous_bbox = track.last_observed_bbox
            for detection_index, detection in enumerate(detections):
                if detection["class_id"] != track.class_id:
                    continue

                overlap_value = _overlap_ratio(previous_bbox, detection["bbox"])
                if overlap_value >= self.duplicate_overlap_threshold:
                    candidate_pairs.append((-overlap_value, track_index, detection_index))

        candidate_pairs.sort()

        matched_track_indices = set()
        matched_detection_indices = set()
        matches = []

        for _, track_index, detection_index in candidate_pairs:
            if track_index in matched_track_indices:
                continue
            if detection_index in matched_detection_indices:
                continue

            matches.append((track_index, detection_index))
            matched_track_indices.add(track_index)
            matched_detection_indices.add(detection_index)

        unmatched_detection_indices = {
            index for index in range(len(detections))
            if index not in matched_detection_indices
        }
        return matches, unmatched_detection_indices

    def update(self, detections):
        for track in self.tracks:
            track.predict()

        overlap_matches, unmatched_detection_indices = self._match_by_previous_frame_overlap(detections)
        matched_track_indices = set()

        for track_index, detection_index in overlap_matches:
            self.tracks[track_index].update(detections[detection_index])
            matched_track_indices.add(track_index)

        candidate_tracks = [
            (track_index, track)
            for track_index, track in enumerate(self.tracks)
            if track_index not in matched_track_indices
        ]
        remaining_detections = [
            detections[index]
            for index in sorted(unmatched_detection_indices)
        ]
        remaining_detection_lookup = sorted(unmatched_detection_indices)

        if candidate_tracks and remaining_detections:
            cost_matrix = np.full((len(candidate_tracks), len(remaining_detections)), 1e6, dtype=float)
            for row_index, (_, track) in enumerate(candidate_tracks):
                for column_index, detection in enumerate(remaining_detections):
                    cost_matrix[row_index, column_index] = self._association_cost(
                        track,
                        detection,
                    )

            _, assigned_track_indices, assigned_detection_indices = lap.lapjv(
                cost_matrix,
                extend_cost=True,
                cost_limit=1e5,
            )

            matched_remaining_detection_indices = set()
            for row_index, detection_index in enumerate(assigned_track_indices):
                if detection_index < 0:
                    continue
                actual_track_index = candidate_tracks[row_index][0]
                actual_detection_index = remaining_detection_lookup[detection_index]
                self.tracks[actual_track_index].update(detections[actual_detection_index])
                matched_remaining_detection_indices.add(actual_detection_index)
                matched_track_indices.add(actual_track_index)

            unmatched_detections = [
                detections[index]
                for index in sorted(unmatched_detection_indices)
                if index not in matched_remaining_detection_indices
            ]
        else:
            unmatched_detections = [
                detections[index]
                for index in sorted(unmatched_detection_indices)
            ]

        for detection in unmatched_detections:
            self._make_track(detection)

        self.tracks = [
            track for track in self.tracks
            if track.time_since_update <= self.max_missed
        ]

        return [track.to_dict(self.min_hits) for track in self.tracks]
