import os
import time
import subprocess
import csv
import statistics
import sys

REQUEST_COUNT_FILE = "data/request_count.txt"
SCALING_LOG_FILE = "data/scaling_log_request.csv"

SCALE_UP_THRESHOLD = 7
SCALE_DOWN_THRESHOLD = 4
LATENCY_SLA_AVG = 2500  #ms
LATENCY_SLA_95 = 4000   #ms

MAX_CONTAINERS = 15
MIN_CONTAINERS = 1
CHECK_INTERVAL = 7
WINDOW_SECONDS = 7
COOLDOWN_PERIOD = 30  # secs

last_modified_time = 0
idle_cycles = 0
last_scale_time = 0

if len(sys.argv) != 2 or sys.argv[1] not in ("latency_least", "latency_rr"):
    print("Usage: python3 scalerclat.py [latency_least|latency_rr]")
    sys.exit(1)

LATENCY_LOG_FILE = f"data/{sys.argv[1]}.txt"

def get_request_count():
    if not os.path.exists(REQUEST_COUNT_FILE):
        return 0
    with open(REQUEST_COUNT_FILE, "r") as f:
        try:
            return int(f.read().strip())
        except:
            return 0

def get_recent_latencies():
    if not os.path.exists(LATENCY_LOG_FILE):
        return []
    now = int(time.time())
    latencies = []
    with open(LATENCY_LOG_FILE, "r") as f:
        for line in f:
            try:
                ts, val = line.strip().split(",")
                if now - int(ts) <= WINDOW_SECONDS:
                    latencies.append(float(val))
            except:
                continue
    return latencies

def get_running_backends():
    result = subprocess.run(["podman", "ps", "--format", "{{.Names}}"], capture_output=True, text=True)
    return [line for line in result.stdout.splitlines() if line.startswith("c")]

def scale_up():
    running = get_running_backends()
    print(f"Scale Up: Currently running: {running}")
    if len(running) < MAX_CONTAINERS:
        new_id = len(running) + 1
        name = f"c{new_id}"
        print(f"Scale Up: Launching new container: {name}")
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
        print(f"Scale Down: Stopping container: {target}")
        subprocess.run(["podman", "stop", target])
    else:
        print("Already at minimum containers")

if not os.path.exists(SCALING_LOG_FILE):
    with open(SCALING_LOG_FILE, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["timestamp", "request_count", "avg_latency", "p95_latency", "num_containers"])

def run_scaling_controller():
    global last_modified_time, idle_cycles, last_scale_time
    while True:
        if os.path.exists(REQUEST_COUNT_FILE):
            current_modified_time = os.path.getmtime(REQUEST_COUNT_FILE)
        else:
            current_modified_time = 0

        if current_modified_time == last_modified_time:
            idle_cycles += 1
        else:
            idle_cycles = 0
        last_modified_time = current_modified_time

        if idle_cycles >= 2:
            print("Idle detected: no new request updates.")
            idle_cycles = 0
            open(REQUEST_COUNT_FILE, "w").close()
            print("Request count reset to 0 due to idle.")

        count = get_request_count()
        latencies = get_recent_latencies()

        avg_latency = statistics.mean(latencies) if latencies else 0
        p95_latency = statistics.quantiles(latencies, n=100)[94] if len(latencies) >= 5 else 0

        print(f"INFO: Count: {count}, Avg Latency: {avg_latency:.2f}, P95: {p95_latency:.2f}, Samples: {len(latencies)}")

        now = time.time()
        if (count >= SCALE_UP_THRESHOLD and (
            (latencies and avg_latency > LATENCY_SLA_AVG) or
            (len(latencies) >= 5 and p95_latency > LATENCY_SLA_95)
        )) and now - last_scale_time >= COOLDOWN_PERIOD:
            print("Scaling UP triggered")
            scale_up()
            last_scale_time = now

        elif (count <= SCALE_DOWN_THRESHOLD and (
            not latencies or (avg_latency < 1500 and p95_latency < 2000)
        )) and now - last_scale_time >= COOLDOWN_PERIOD:
            print("Scaling DOWN triggered")
            scale_down()
            last_scale_time = now

        timestamp = time.strftime('%H:%M:%S', time.localtime())
        running_backends = len(get_running_backends())
        with open(SCALING_LOG_FILE, "a", newline="") as f:
            writer = csv.writer(f)
            writer.writerow([timestamp, count, round(avg_latency, 2), round(p95_latency, 2), running_backends])

        time.sleep(CHECK_INTERVAL)

if __name__ == "__main__":
    run_scaling_controller()
