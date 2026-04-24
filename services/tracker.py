class SimpleTracker:
    def __init__(self, max_distance=90, max_missed=12, min_hits=3):
        self.next_id = 0
        self.tracks = {}
        self.max_distance = max_distance
        self.max_missed = max_missed
        self.min_hits = min_hits

    def _center(self, bbox):
        x1, y1, x2, y2 = bbox
        return ((x1 + x2) // 2, (y1 + y2) // 2)

    def _distance(self, center_a, center_b):
        dx = center_a[0] - center_b[0]
        dy = center_a[1] - center_b[1]
        return (dx * dx + dy * dy) ** 0.5

    def _make_track(self, detection):
        center = self._center(detection["bbox"])
        track = {
            "id": self.next_id,
            "bbox": detection["bbox"],
            "center": center,
            "previous_center": center,
            "class_id": detection["class_id"],
            "class_name": detection["class_name"],
            "confidence": detection["confidence"],
            "age": 1,
            "hits": 1,
            "missed_frames": 0,
            "is_confirmed": False,
        }
        self.tracks[self.next_id] = track
        self.next_id += 1

    def update(self, detections):
        detection_centers = [self._center(det["bbox"]) for det in detections]
        unmatched_track_ids = set(self.tracks.keys())
        unmatched_detection_ids = set(range(len(detections)))
        matches = []

        candidate_pairs = []
        for track_id, track in self.tracks.items():
            for detection_id, center in enumerate(detection_centers):
                distance = self._distance(track["center"], center)
                if distance <= self.max_distance:
                    candidate_pairs.append((distance, track_id, detection_id))

        candidate_pairs.sort(key=lambda item: item[0])

        for _, track_id, detection_id in candidate_pairs:
            if track_id not in unmatched_track_ids:
                continue
            if detection_id not in unmatched_detection_ids:
                continue

            matches.append((track_id, detection_id))
            unmatched_track_ids.remove(track_id)
            unmatched_detection_ids.remove(detection_id)

        for track_id, detection_id in matches:
            track = self.tracks[track_id]
            detection = detections[detection_id]
            new_center = detection_centers[detection_id]

            track["previous_center"] = track["center"]
            track["center"] = new_center
            track["bbox"] = detection["bbox"]
            track["class_id"] = detection["class_id"]
            track["class_name"] = detection["class_name"]
            track["confidence"] = detection["confidence"]
            track["age"] += 1
            track["hits"] += 1
            track["missed_frames"] = 0
            track["is_confirmed"] = track["hits"] >= self.min_hits

        expired_track_ids = []
        for track_id in unmatched_track_ids:
            track = self.tracks[track_id]
            track["age"] += 1
            track["missed_frames"] += 1
            if track["missed_frames"] > self.max_missed:
                expired_track_ids.append(track_id)

        for track_id in expired_track_ids:
            del self.tracks[track_id]

        for detection_id in unmatched_detection_ids:
            self._make_track(detections[detection_id])

        return list(self.tracks.values())
