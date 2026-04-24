from ultralytics import YOLO

model = YOLO("yolov8n.pt")  # lightweight & fast

VEHICLE_CLASSES = [1, 2, 3, 4, 5, 6, 7, 8]
# bicycle=1, car=2, motorcycle=3, airplane=4,
# bus=5, train=6, truck=7, boat=8 (COCO)

CLASS_NAMES = {
    1: "bicycle",
    2: "car",
    3: "motorcycle",
    4: "airplane",
    5: "bus",
    6: "train",
    7: "truck",
    8: "boat",
}

def detect(frame):
    results = model(frame)[0]

    detections = []

    for box in results.boxes:
        cls = int(box.cls[0])
        if cls in VEHICLE_CLASSES:
            x1, y1, x2, y2 = map(int, box.xyxy[0])
            conf = float(box.conf[0])
            detections.append(
                {
                    "bbox": [x1, y1, x2, y2],
                    "confidence": conf,
                    "class_id": cls,
                    "class_name": CLASS_NAMES.get(cls, "vehicle"),
                }
            )

    return detections
