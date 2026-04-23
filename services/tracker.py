import numpy as np

class SimpleTracker:
    def __init__(self):
        self.next_id = 0
        self.objects = {}

    def update(self, detections):
        updated_objects = {}

        for det in detections:
            x1, y1, x2, y2 = det["bbox"]
            cx = (x1 + x2) // 2
            cy = (y1 + y2) // 2

            assigned = False

            for obj_id, (px, py) in self.objects.items():
                if abs(cx - px) < 50 and abs(cy - py) < 50:
                    updated_objects[obj_id] = (cx, cy)
                    assigned = True
                    break

            if not assigned:
                updated_objects[self.next_id] = (cx, cy)
                self.next_id += 1

        self.objects = updated_objects
        return self.objects
