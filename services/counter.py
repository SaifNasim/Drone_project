class VehicleCounter:
    def __init__(self, line_y):
        self.line_y = line_y
        self.counted_ids = set()
        self.total = 0

    def update(self, objects):
        for obj_id, (x, y) in objects.items():
            if obj_id not in self.counted_ids and y > self.line_y:
                self.counted_ids.add(obj_id)
                self.total += 1

        return self.total