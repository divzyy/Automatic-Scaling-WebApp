# Automatically Scaling Watermark Web Service

Cloud Computing (Spring 2025), Assignment 1, Leiden University.

A small containerised web application that adds a watermark to uploaded images and scales itself up and down under load. The project compares two load balancers and two autoscaling controllers, using Locust to generate client traffic. The full write-up was submitted separately as the assignment report.

## How it works

```
Locust (host) ──HTTP POST──▶ Load balancer container ──▶ Backend containers c1..cN (watermark FaaS)
                                     │                              ▲
                         writes request counts / latencies          │ podman run / stop
                                     ▼                              │
                              data/ (shared volume) ◀── Scaling controller (host)
```

All containers run on a custom Podman network called `mynet` and share the `data/` folder as a volume.

## Files

| File | What it does |
| --- | --- |
| `main.py`, `Dockerfile`, `requirements.txt` | Watermark function (Google Functions Framework), provided by the course. The backend container image. |
| `lbrr.py`, `Dockerfile.lbrr` | Round-robin load balancer (Flask). |
| `lbleast.py`, `Dockerfile.lbleast` | Least-requests load balancer (Flask). |
| `init_backends.py` | Registers backends `c1`–`c3` with the load balancer on start-up. |
| `scaleone.py` | Scaling controller based on request count and latency (average and 95th percentile). |
| `scaletwo.py` | Scaling controller based on response time only. |
| `locustfilecal.py` | Locust load for the calibration runs (one image and watermark size per run). |
| `locustfilerandom.py` | Locust load for the final runs (random image and watermark size). |
| `spawntime.py` | Measures how long a new container takes to answer its first request. |
| `test_watermark.py` | Sends a single image to the service for a quick manual test. |
| `data/watermarks/` | Watermark images (`small`, `medium`, `large`) and test images. |
| `results/` | Locust stats, scaling logs and graphs from the calibration, spawn-time and final experiments. |

## Running it

Tested on Ubuntu 24.04 with Podman 4.9, Python 3.10 and Locust 2.16.

```bash
# Network and images
podman network create mynet
podman build -t container-image -f Dockerfile .
podman build -t lbrr -f Dockerfile.lbrr .
podman build -t lbleast -f Dockerfile.lbleast .

# Backends
for c in c1 c2 c3; do
  podman run -d --rm --name $c --network mynet -v "$PWD/data:/app/data" container-image
done

# Load balancer (round robin shown; use lbleast for least-requests)
podman run -d --rm --name lb --network mynet -p 8080:8080 -v "$PWD/data:/app/data" lbrr

# Scaling controller on the host (pick one)
python3 scaleone.py latency_rr      # or latency_least with lbleast
python3 scaletwo.py

# Load generator
pip install locust
locust -f locustfilerandom.py --headless
```

The scaling controllers start and stop containers named `c<N>` from the `container-image` image, so the image and network names above must match.

## Results

The calibration runs (single and multiple containers) set the SLA used by the controllers: 2.5 s average and 4 s 95th-percentile latency. The final experiment ran all four load balancer and controller combinations. The graphs and CSV logs are in `results/`, and the comparison of all four combinations was written up in the assignment report.

## Note

`main.py` is course material, copyright Leiden University, and is included only so the project can run.
