from locust import HttpUser, task, between, LoadTestShape
import os
import time
import random

OUTPUT_DIR = "output_images"
os.makedirs(OUTPUT_DIR, exist_ok=True)

class WatermarkUser(HttpUser):
    wait_time = between(3, 5)
    host = "http://localhost:8080"  # Change to 8081 for lbleast

    def on_start(self):
        self.image_choices = [
            "data/watermarks/test_small.jpg",
            "data/watermarks/test_medium.jpg",
            "data/watermarks/test_large.jpg"
        ]
        self.watermark_sizes = ["small", "medium", "large"]

    @task
    def send_watermark_request(self):
        image_path = random.choice(self.image_choices)
        watermark_size = random.choice(self.watermark_sizes)

        if not os.path.exists(image_path):
            print(f"ERROR: Image not found: {image_path}")
            return
        
        image_name = os.path.basename(image_path).split(".")[0]
        output_filename = f"{image_name}__{watermark_size}.jpg"
        output_path = os.path.join(OUTPUT_DIR, output_filename)

        with open(image_path, "rb") as img_file:
            files = {"image": (os.path.basename(image_path), img_file, "image/jpeg")}
            data = {"watermark-size": watermark_size}

            start = time.time()
            response = self.client.post("/", files=files, data=data)
            end = time.time()
            duration = round((end - start) * 1000, 2)

            if response.status_code == 200 and 'image' in response.headers.get("Content-Type", ""):
                with open(output_path, "wb") as out_file:
                    out_file.write(response.content)
                print(f"OK: {watermark_size} on {image_name} \u2192 {duration} ms \u2192 Saved as {output_filename}")
            else:
                print(f"FAIL: {image_name} + {watermark_size}. Status: {response.status_code}")

class StagedLoadShape(LoadTestShape):
    stages = [
        {"duration": 60, "users": 30, "spawn_rate": 5},
        {"duration": 150, "users": 100, "spawn_rate": 4},
        {"duration": 240, "users": 150, "spawn_rate": 3},
        {"duration": 300, "users": 75, "spawn_rate": 2},
        {"duration": 360, "users": 125, "spawn_rate": 4},
        {"duration": 420, "users": 25, "spawn_rate": 2},
    ]

    def tick(self):
        run_time = self.get_run_time()
        for stage in self.stages:
            if run_time < stage["duration"]:
                return (stage["users"], stage["spawn_rate"])
        return None
