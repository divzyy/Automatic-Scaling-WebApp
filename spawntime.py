import subprocess
import time
import requests
import os
import sys
import csv

CONTAINER_NAME = "spawn_test"
IMAGE_NAME = "container-image"
NETWORK_NAME = "mynet"
PORT = 8080
CHECK_URL = f"http://{CONTAINER_NAME}:{PORT}"
CSV_FILE = "spawn_times.csv"
TIMEOUT = 30
INTERVAL = 0.5

def start_container():
    subprocess.run([
        "podman", "run", "-d",
        "--name", CONTAINER_NAME,
        "--network", NETWORK_NAME,
        "-v", f"{os.getcwd()}/data:/app/data",
        IMAGE_NAME
    ], check=True)

def stop_and_remove_container():
    subprocess.run(["podman", "stop", CONTAINER_NAME])
    subprocess.run(["podman", "rm", CONTAINER_NAME])

def wait_for_first_response(image_path, watermark_size):
    for _ in range(int(TIMEOUT / INTERVAL)):
        try:
            with open(image_path, "rb") as img:
                files = {"image": (os.path.basename(image_path), img, "image/jpeg")}
                data = {"watermark-size": watermark_size}
                r = requests.post(CHECK_URL, files=files, data=data, timeout=2)
                if r.status_code == 200:
                    break
        except:
            time.sleep(INTERVAL)

def log_spawn_time(image_path, watermark_size, elapsed):
    new_file = not os.path.exists(CSV_FILE)
    with open(CSV_FILE, "a", newline="") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(["Image", "WatermarkSize", "SpawnTimeSeconds"])
        writer.writerow([os.path.basename(image_path), watermark_size, elapsed])

def main():
    if len(sys.argv) != 3:
        print("Usage: python3 spawntime.py <image_path> <watermark_size>")
        sys.exit(1)

    image_path = sys.argv[1]
    watermark_size = sys.argv[2]

    start = time.time()

    start_container()
    wait_for_first_response(image_path, watermark_size)

    end = time.time()
    elapsed = round(end - start, 2)

    print(f"OK: Container responded in {elapsed} seconds")
    log_spawn_time(image_path, watermark_size, elapsed)

    stop_and_remove_container()

if __name__ == "__main__":
    main()
