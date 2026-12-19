from locust import HttpUser, task, between, LoadTestShape
import os
import time

IMAGE_PATH = os.environ.get("IMAGE_PATH", "data/watermarks/test_small.jpg")
WATERMARK_SIZE = os.environ.get("WATERMARK_SIZE", "small")

OUTPUT_DIR = "output_images"
os.makedirs(OUTPUT_DIR, exist_ok=True)

class WatermarkUser(HttpUser):
    wait_time = between(2, 4)
    host = "http://localhost:8080"

    @task
    def send_watermark_request(self):
        if not os.path.exists(IMAGE_PATH):
            print(f"ERROR: Image not found: {IMAGE_PATH}")
            return

        image_name = os.path.basename(IMAGE_PATH).split(".")[0]
        output_filename = f"{image_name}__{WATERMARK_SIZE}.jpg"
        output_path = os.path.join(OUTPUT_DIR, output_filename)

        with open(IMAGE_PATH, "rb") as img_file:
            files = {"image": (os.path.basename(IMAGE_PATH), img_file, "image/jpeg")}
            data = {"watermark-size": WATERMARK_SIZE}

            start = time.time()
            response = self.client.post("/", files=files, data=data)
            end = time.time()
            duration = round((end - start) * 1000, 2)

            if response.status_code == 200 and 'image' in response.headers.get("Content-Type", ""):
                with open(output_path, "wb") as out_file:
                    out_file.write(response.content)
                print(f"OK: {WATERMARK_SIZE} on {image_name} \u2192 {duration} ms \u2192 Saved as {output_filename}")
            else:
                print(f"FAIL: {image_name} + {WATERMARK_SIZE}. Status: {response.status_code}")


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
