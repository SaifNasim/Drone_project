class VehicleCounter:
    def __init__(self, line_y, band_height=20):
        self.line_y = line_y
        self.band_height = band_height
        self.total = 0
        self.track_states = {}

    def _zone_for_y(self, y_value):
        if y_value < self.line_y - self.band_height:
            return "above"
        if y_value > self.line_y + self.band_height:
            return "below"
        return "band"

    def update(self, tracks):
        for track in tracks:
            track_id = track["id"]
            current_y = track["center"][1]
            previous_y = track["previous_center"][1]
            current_zone = self._zone_for_y(current_y)
            previous_zone = self._zone_for_y(previous_y)

            state = self.track_states.setdefault(
                track_id,
                {
                    "last_stable_zone": previous_zone,
                    "counted": False,
                },
            )

            if track["missed_frames"] > 0:
                continue

            if not track["is_confirmed"]:
                continue

            if current_zone == "band":
                continue

            if (
                not state["counted"]
                and state["last_stable_zone"] == "above"
                and current_zone == "below"
            ):
                state["counted"] = True
                self.total += 1

            state["last_stable_zone"] = current_zone

        active_track_ids = {track["id"] for track in tracks}
        stale_track_ids = [
            track_id for track_id in self.track_states
            if track_id not in active_track_ids
        ]
        for track_id in stale_track_ids:
            del self.track_states[track_id]

        return self.total
