"""Checks a BuildRight.exe that has just been started: it answers, makes a house, and gives every download."""
import json
import time
import urllib.request

URL = "http://127.0.0.1:47110"


def call(method: str, path: str, data: dict | None = None, token: str = "") -> bytes:
    head = {"content-type": "application/json", **({"authorization": f"Bearer {token}"} if token else {})}
    r = urllib.request.Request(URL + path, method=method, data=json.dumps(data).encode() if data else None, headers=head)
    return urllib.request.urlopen(r, timeout=60).read()


for left in range(120, -1, -1):
    try:
        call("GET", "/api/v1/health")
        break
    except OSError:
        if not left:
            raise
        time.sleep(1)
print("started")
assert b"BuildRight" in call("GET", "/")
token = json.loads(call("POST", "/api/v1/auth/signup", {"email": "check@example.com", "password": "only for this check"}))["token"]
plot = {"width": 40, "depth": 60, "road_width": 30, "road_sides": ["S"], "unit": "ft"}
house = json.loads(call("POST", "/api/v1/projects", {"name": "Check", "plot": plot}, token))["project_id"]
made = json.loads(call("POST", f"/api/v1/projects/{house}/chat", {"text": "2BHK with parking", "lang": "en"}, token))
assert len(made["plan"]["rooms"]) >= 5, made["reply"]
for kind, start in (("dxf", b"  0"), ("pdf", b"%PDF"), ("png", b"\x89PNG"), ("csv", b"\xef\xbb\xbf")):
    assert call("GET", f"/api/v1/projects/{house}/export?format={kind}", token=token).startswith(start), kind
    print(kind, "works")
