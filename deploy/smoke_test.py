"""Check a running copy with the sample class: 6 documents, 15 pairs, top score 83.0%."""
import json
import sys
import time
import urllib.request

url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"

for attempt in range(30):
    try:
        with urllib.request.urlopen(url + "/api/sample", timeout=5) as response:
            sample = json.load(response)
        break
    except OSError:
        time.sleep(1)
else:
    sys.exit("Smoke test FAILED: the server did not answer.")

request = urllib.request.Request(url + "/api/analyze", data=json.dumps(sample).encode(),
                                 headers={"Content-Type": "application/json"})
with urllib.request.urlopen(request, timeout=30) as response:
    result = json.load(response)

top = result["pairs"][0]["similarity"] if result["pairs"] else None
found = (len(result["documents"]), len(result["pairs"]), top)
if found != (6, 15, 83.0):
    sys.exit(f"Smoke test FAILED: expected (6, 15, 83.0), got {found}")
print("Smoke test passed: 6 documents, 15 pairs, top score 83.0%")
