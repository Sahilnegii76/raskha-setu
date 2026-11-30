import urllib.request, json, time, sys

KEY = sys.argv[1]
URL = "http://localhost:5000/api/sensor/data"
level = 1.0

while True:
    level += 0.4
    body = json.dumps({"key": KEY, "value": round(level, 2)}).encode()
    req = urllib.request.Request(URL, body, {"Content-Type": "application/json"})
    print(level, urllib.request.urlopen(req).read().decode())
    time.sleep(3)