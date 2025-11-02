from flask import Flask, request, jsonify, send_from_directory
from ultralytics import YOLO
import numpy as np
import cv2
import os
import json

app = Flask(__name__)

# ------------------ MODEL SETUP ------------------
food_model = YOLO("food_model.pt")
area_model = YOLO("weight_model.pt")

# ------------------ REFERENCE DATA ------------------
food_reference = {
    "appam":              {"area": 4800, "weight": 70},
    "beetroot poriyal":   {"area": 4000, "weight": 60},
    "boiled egg":         {"area": 2000, "weight": 50},
    "carrot poriyal":     {"area": 3800, "weight": 60},
    "chicken 65":         {"area": 5000, "weight": 100},
    "dosa":               {"area": 5000, "weight": 80},    # reference
    "idly":               {"area": 2500, "weight": 50},    # reference
    "kaara chutney":      {"area": 1500, "weight": 40},
    "kali":               {"area": 6000, "weight": 100},
    "koozh":              {"area": 7000, "weight": 150},
    "lemon satham":       {"area": 8000, "weight": 120},
    "medu vadai":         {"area": 2800, "weight": 60},
    "nandu masala":       {"area": 6000, "weight": 120},
    "nei satham":         {"area": 8500, "weight": 130},
    "paal kolukattai":    {"area": 5500, "weight": 100},
    "paneer masala":      {"area": 6500, "weight": 120},
    "parupu vadai":       {"area": 2600, "weight": 55},
    "pidi kolukattai":    {"area": 4000, "weight": 80},
    "poorna kolukattai":  {"area": 3000, "weight": 60},
    "prawn thokku":       {"area": 5500, "weight": 100},
    "puthina chutney":    {"area": 1200, "weight": 35},
    "sambar":             {"area": 2000, "weight": 80},
    "sambar satham":      {"area": 8500, "weight": 130},
    "satham":             {"area": 8000, "weight": 100},   # reference (rice)
    "thengai chutney":    {"area": 1500, "weight": 40},
    "ven pongal":         {"area": 7500, "weight": 120},
    "Biriyani":           {"area": 9000, "weight": 150}
}
# ------------------ STATIC FILES ------------------
@app.route('/')
def home():
    return send_from_directory('.', 'index.html')

@app.route('/<path:path>')
def static_files(path):
    return send_from_directory('.', path)

# ------------------ DETECT ------------------
@app.route('/detect', methods=['POST'])
def detect_food():
    if 'image' not in request.files:
        return jsonify({"error": "No image uploaded"}), 400

    file = request.files['image']
    npimg = np.frombuffer(file.read(), np.uint8)
    img = cv2.imdecode(npimg, cv2.IMREAD_COLOR)

    results = food_model(img)
    foods = []
    for r in results:
        for box in r.boxes:
            cls_id = int(box.cls[0])
            foods.append(r.names[cls_id])

    foods = list(set(foods))
    return jsonify({"foods": foods})

# ------------------ ESTIMATE WEIGHT ------------------
@app.route('/estimate', methods=['POST'])
def estimate_weight():
    if 'image' not in request.files:
        return jsonify({"error": "No image uploaded"}), 400

    image = request.files['image']
    img_bytes = np.frombuffer(image.read(), np.uint8)
    img = cv2.imdecode(img_bytes, cv2.IMREAD_COLOR)

    results = area_model(img)
    estimated_weights = {}

    for r in results:
        # ✅ Check if segmentation masks exist
        if hasattr(r, "masks") and r.masks is not None:
            masks = getattr(r.masks, "xy", None) or getattr(r.masks, "segments", None)

            if masks:
                for mask, cls in zip(masks, r.boxes.cls):
                    label = r.names[int(cls)].lower().strip()
                    polygon = np.array(mask, dtype=np.int32)

                    if polygon.shape[0] > 2:  # polygon must have at least 3 points
                        area = cv2.contourArea(polygon)
                    else:
                        area = 0

                    if label in food_reference:
                        ref = food_reference[label]
                        est_weight = (area / ref["area"]) * ref["weight"]
                        estimated_weights[label] = round(est_weight, 2)
                    else:
                        estimated_weights[label] = round(area * 0.02, 2)
            else:
                for cls in r.boxes.cls:
                    label = r.names[int(cls)]
                    estimated_weights[label] = 0
        else:
            # ✅ Handle models that produce only bounding boxes
            for box, cls in zip(r.boxes.xyxy, r.boxes.cls):
                x1, y1, x2, y2 = map(float, box)
                area = (x2 - x1) * (y2 - y1)
                label = r.names[int(cls)].lower().strip()

                if label in food_reference:
                    ref = food_reference[label]
                    est_weight = (area / ref["area"]) * ref["weight"]
                    estimated_weights[label] = round(est_weight, 2)
                else:
                    estimated_weights[label] = round(area * 0.02, 2)

    return jsonify({"weights": estimated_weights})

# ------------------ CALCULATE NUTRITION ------------------
@app.route('/nutrition', methods=['POST'])
def calculate_nutrition():
    data = request.get_json()
    weights = data.get("weights", {})

    # Simplified dummy nutrition table
    nutrition_data = {
        "lemonrice": {"cal": 200, "protein": 4, "carbs": 32, "fat": 6},
        "idli": {"cal": 58, "protein": 2, "carbs": 12, "fat": 0.4},
        "dosa": {"cal": 133, "protein": 3, "carbs": 18, "fat": 5},
        "rice": {"cal": 130, "protein": 2.4, "carbs": 28, "fat": 0.3},
        "chapati": {"cal": 120, "protein": 3, "carbs": 18, "fat": 3},
        "poori": {"cal": 150, "protein": 2, "carbs": 14, "fat": 10}
    }

    total_calories = 0
    details = []

    for food, weight in weights.items():
        food_l = food.lower()
        if food_l in nutrition_data:
            base = nutrition_data[food_l]
            cal = round((weight / 100) * base["cal"], 1)
            details.append({
                "food": food,
                "calories": cal,
                "protein": round((weight / 100) * base["protein"], 1),
                "carbs": round((weight / 100) * base["carbs"], 1),
                "fat": round((weight / 100) * base["fat"], 1)
            })
            total_calories += cal
        else:
            details.append({
                "food": food,
                "calories": round(weight * 1.2, 1),
                "protein": 0,
                "carbs": 0,
                "fat": 0
            })
            total_calories += round(weight * 1.2, 1)

    return jsonify({"total_calories": total_calories, "details": details})

# ------------------ RUN ------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
