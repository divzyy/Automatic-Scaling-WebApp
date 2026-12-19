from flask import Flask, request, abort, jsonify, Response
import requests
import os
import socket
import threading
import time
import json

app = Flask(__name__)

BACKEND_COUNT_FILE = "/app/data/backend_count.json"
REQUEST_COUNT_FILE = "/app/data/request_count.txt"
RESPONSE_TIME_FILE = "/app/data/response_time.txt"
LATENCY_LOG_FILE = "/app/data/latency_least.txt"

active_backends = {}
backends_lock = threading.Lock()

def is_container_alive(url):
    try:
        host = url.split("//")[1].split(":")[0]
        port = int(url.split(":")[-1])
        with socket.create_connection((host, port), timeout=1):
            return True
    except:
        return False

def load_request_counts():
    if os.path.exists(BACKEND_COUNT_FILE):
        try:
            with open(BACKEND_COUNT_FILE, "r") as f:
                return json.load(f)
        except:
            return {}
    return {}

def save_request_counts(counts):
    with open(BACKEND_COUNT_FILE, "w") as f:
        json.dump(counts, f)

@app.route("/", methods=["POST"])
def handle_request():
    if "watermark-size" not in request.form or "image" not in request.files:
        abort(400, "Missing 'watermark-size' or 'image' in form data")

    watermark_size = request.form["watermark-size"]
    image_file = request.files["image"]

    with backends_lock:
        live_backends = {id: url for id, url in active_backends.items() if is_container_alive(url)}
        if not live_backends:
            abort(503, "There are no live backend containers available")

    counts = load_request_counts()
    for url in live_backends.values():
        if url not in counts:
            counts[url] = 0

    target = min(live_backends.values(), key=lambda url: counts.get(url, 0))
    counts[target] += 1
    save_request_counts(counts)

    try:
        if os.path.exists(REQUEST_COUNT_FILE):
            with open(REQUEST_COUNT_FILE, "r") as f:
                count = int(f.read().strip() or "0")
        else:
            count = 0
        count += 1

        with open(REQUEST_COUNT_FILE, "r+") as f:
            f.seek(0)
            f.write(str(count))
            f.truncate()

        if os.path.exists(REQUEST_COUNT_FILE):
            os.utime(REQUEST_COUNT_FILE, None)

        print(f"Updated request count: {count}")
    except Exception as e:
        print(f"Could not update request count: {e}")

    print(f"Forwarding request to {target}")

    try:
        files = {"image": (image_file.filename, image_file.stream, image_file.mimetype)}
        data = {"watermark-size": watermark_size}

        start = time.time()
        resp = requests.post(target, files=files, data=data)
        end = time.time()
        duration = round(end - start, 4)

        try:
            with open(LATENCY_LOG_FILE, "a") as f:
                f.write(f"{int(time.time())},{duration * 1000:.2f}\n") 
        except Exception as e:
            print(f"Latency log error: {e}")

        try:
            with open(RESPONSE_TIME_FILE, "a") as f:
                f.write(f"{duration}\n")
        except:
            pass

        return Response(resp.content, status=resp.status_code, content_type=resp.headers.get("Content-Type"))
    except Exception as e:
        print(f"Error in forwarding request: {e}")
        abort(502, f"Failed to forward the request to backend: {target}")

@app.route("/backends", methods=["POST"])
def add_backend():
    data = request.get_json()
    if not data or 'id' not in data or 'url' not in data:
        return jsonify({"Error": "Expected JSON with 'id' and 'url'"}), 400

    with backends_lock:
        active_backends[data['id']] = data['url']
    return jsonify({"Message": f"Backend {data['id']} added"}), 201

@app.route("/backends/<container_id>", methods=["DELETE"])
def remove_backend(container_id):
    with backends_lock:
        if container_id in active_backends:
            del active_backends[container_id]
            return jsonify({"Message": f"Backend {container_id} removed"}), 200
        else:
            return jsonify({"Error": f"Backend {container_id} not found"}), 404

@app.route("/backends", methods=["GET"])
def get_backends():
    with backends_lock:
        return jsonify(dict(active_backends)), 200

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    app.run(host="0.0.0.0", port=port, threaded=True)


