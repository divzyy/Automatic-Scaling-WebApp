import os
import time
import subprocess
import csv

RESPONSE_TIME_FILE = "data/response_time.txt"
SCALING_LOG_FILE = "scaling_log_response.csv"

SCALE_UP_THRESHOLD_AVG = 2500     # in ms
SCALE_UP_THRESHOLD_P95 = 4000     # in ms
MAX_CONTAINERS = 15
MIN_CONTAINERS = 1
CHECK_INTERVAL = 7
WINDOW_SIZE = 7
COOLDOWN_PERIOD = 30  # secs

last_modified_time = 0
idle_cycles = 0
last_scale_time = 0

def get_window_latencies():
    if not os.path.exists(RESPONSE_TIME_FILE):
        return []
    with open(RESPONSE_TIME_FILE, "r") as f:
        lines = f.read().strip().splitlines()
        return [float(x) for x in lines if x.strip()]

def get_running_backends():
    result = subprocess.run(["podman", "ps", "--format", "{{.Names}}"], capture_output=True, text=True)
    return [line for line in result.stdout.splitlines() if line.startswith("c")]

def scale_up():
    running = get_running_backends()
    if len(running) < MAX_CONTAINERS:
        new_id = len(running) + 1
        name = f"c{new_id}"
        subprocess.run([
            "podman", "run", "--rm", "-d",
            "--name", name,
            "--network", "mynet",
            "-v", f"{os.getcwd()}/data:/app/data",
            "container-image"
        ])
        print(f"Scaled UP: Started container {name}")
    else:
        print("Already at max containers")

def scale_down():
    running = get_running_backends()
    if len(running) > MIN_CONTAINERS:
        target = sorted(running)[-1]
        subprocess.run(["podman", "stop", target])
        print(f"Scaled DOWN: Stopped container {target}")
    else:
        print("Already at minimum containers")

if not os.path.exists(SCALING_LOG_FILE):
    with open(SCALING_LOG_FILE, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp", "avg_latency_ms", "p95_latency_ms", "num_containers"])

def run_scaling_controller():
    global last_modified_time, idle_cycles, last_scale_time
    while True:
        if os.path.exists(RESPONSE_TIME_FILE):
            current_modified_time = os.path.getmtime(RESPONSE_TIME_FILE)
        else:
            current_modified_time = 0

        if current_modified_time == last_modified_time:
            idle_cycles += 1
        else:
            idle_cycles = 0
        last_modified_time = current_modified_time

        if idle_cycles >= 2:
            open(RESPONSE_TIME_FILE, "w").close()
            print("Idle detected: response_time.txt reset.")
            idle_cycles = 0

        times = get_window_latencies()
        now = time.time()

        if not times:
            if now - last_scale_time >= COOLDOWN_PERIOD:
                scale_down()
                last_scale_time = now
            avg_latency_ms = 0
            p95_latency_ms = 0
        else:
            window = times[-WINDOW_SIZE:]
            avg_latency_ms = (sum(window) / len(window)) * 1000
            p95_latency_ms = sorted(window)[int(0.95 * len(window)) - 1] * 1000 if len(window) >= 5 else 0

            print(f"INFO: Avg: {avg_latency_ms:.2f} ms | P95: {p95_latency_ms:.2f} ms | Samples: {len(window)}")

            if (avg_latency_ms > SCALE_UP_THRESHOLD_AVG or p95_latency_ms > SCALE_UP_THRESHOLD_P95) and now - last_scale_time >= COOLDOWN_PERIOD:
                print("Scaling UP triggered")
                scale_up()
                last_scale_time = now

            elif (avg_latency_ms < 1500 and p95_latency_ms < 2000) and now - last_scale_time >= COOLDOWN_PERIOD:
                print("Scaling DOWN triggered")
                scale_down()
                last_scale_time = now

        timestamp = time.strftime('%H:%M:%S', time.localtime())
        running_backends = len(get_running_backends())
        with open(SCALING_LOG_FILE, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([timestamp, round(avg_latency_ms, 2), round(p95_latency_ms, 2), running_backends])

        time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    run_scaling_controller()
