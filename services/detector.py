from ultralytics import YOLO

model = YOLO("yolov8n.pt")  # lightweight & fast

VEHICLE_CLASSES = [2, 3, 5, 7]
# car=2, motorcycle=3, bus=5, truck=7 (COCO)

CLASS_NAMES = {
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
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
