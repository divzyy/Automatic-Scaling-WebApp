import requests
import time

time.sleep(2)

backends = {
    "c1": "http://c1:8080",
    "c2": "http://c2:8080",
    "c3": "http://c3:8080"
}

for backend_id, url in backends.items():
    try:
        r = requests.post("http://localhost:8080/backends", json={"id": backend_id, "url": url})
        print(f"Registered {backend_id}: {r.status_code}")
    except Exception as e:
        print(f"Failed to register {backend_id}: {e}")
