class VehicleCounter:
    def __init__(
        self,
        line_y,
        band_height=18,
    ):
        self.line_y = line_y
        self.band_height = band_height
        self.cross_down_total = 0
        self.cross_up_total = 0
        self.seen_track_ids = set()
        self.track_states = {}

    def _zone_for_y(self, y_value):
        if y_value < self.line_y - self.band_height:
            return "above"
        if y_value > self.line_y + self.band_height:
            return "below"
        return "band"

    def update(self, tracks, frame_index):
        del frame_index
        active_track_ids = set()

        for track in tracks:
            track_id = track["id"]
            active_track_ids.add(track_id)

            state = self.track_states.setdefault(
                track_id,
                {
                    "crossed_down": False,
                    "crossed_up": False,
                    "stable_above_seen": False,
                    "stable_below_seen": False,
                    "last_zone": self._zone_for_y(track["previous_center"][1]),
                },
            )

            if track["missed_frames"] > 0 or not track["is_confirmed"]:
                continue

            self.seen_track_ids.add(track_id)

            previous_y = track["previous_center"][1]
            current_y = track["center"][1]
            movement_y = current_y - previous_y

            previous_zone = self._zone_for_y(previous_y)
            current_zone = self._zone_for_y(current_y)

            if previous_zone == "above" or current_zone == "above":
                state["stable_above_seen"] = True
            if previous_zone == "below" or current_zone == "below":
                state["stable_below_seen"] = True

            crossed_down = (
                previous_y < self.line_y - self.band_height
                and current_y > self.line_y + self.band_height
            )
            entered_below_after_approach = (
                state["stable_above_seen"]
                and state["last_zone"] in {"above", "band"}
                and current_zone == "below"
            )
            crossed_up = (
                previous_y > self.line_y + self.band_height
                and current_y < self.line_y - self.band_height
            )
            entered_above_after_approach = (
                state["stable_below_seen"]
                and state["last_zone"] in {"below", "band"}
                and current_zone == "above"
            )

            if (
                not state["crossed_down"]
                and movement_y > 0
                and (crossed_down or entered_below_after_approach)
            ):
                self.cross_down_total += 1
                state["crossed_down"] = True

            if (
                not state["crossed_up"]
                and movement_y < 0
                and (crossed_up or entered_above_after_approach)
            ):
                self.cross_up_total += 1
                state["crossed_up"] = True

            if current_zone != "band":
                state["last_zone"] = current_zone

        stale_track_ids = [
            track_id for track_id in self.track_states
            if track_id not in active_track_ids
        ]
        for track_id in stale_track_ids:
            del self.track_states[track_id]

        return self.summary()

    def summary(self):
        return {
            "approximate_total": len(self.seen_track_ids),
            "crossed_down_total": self.cross_down_total,
            "crossed_up_total": self.cross_up_total,
            "crossed_total": self.cross_down_total + self.cross_up_total,
        }
