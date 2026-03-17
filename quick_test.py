import requests
import time

BASE = "http://localhost:8000"

print("\n" + "="*60)
print("QUICK API TEST - Checking Slow Endpoints")
print("="*60 + "\n")

tests = [
    ('API Status', '/api/status'),
    ('Monitors', '/api/monitors/'),
]

for name, endpoint in tests:
    try:
        print(f"Testing {name}...", end=" ", flush=True)
        r = requests.get(BASE + endpoint, timeout=15)
        print(f"✅ OK ({r.status_code})")
        data = r.json()
        if 'count' in data:
            print(f"   └─ Objects: {data['count']}")
        elif 'endpoints' in data:
            print(f"   └─ Endpoints: {list(data['endpoints'].keys())}")
    except requests.Timeout:
        print(f"⏱️ TIMEOUT (>15s)")
    except Exception as e:
        print(f"❌ ERROR: {str(e)[:50]}")

print("\n" + "="*60)
