import requests
from datetime import datetime

# Get predictions from last 24 hours
r = requests.get('http://localhost:8000/api/predictions/?hours=24&limit=20', timeout=5)
if r.status_code == 200:
    data = r.json()
    print(f"Total Predictions (last 24 hours): {data['count']}")
    print(f"\nMost Recent 10 Predictions:")
    for i, p in enumerate(data['predictions'][:10], 1):
        pred_time = datetime.fromisoformat(p['prediction_time'].replace('Z', '+00:00').replace('+00:00', ''))
        print(f"{i}. {p['monitor_name']}")
        print(f"   Created: {p['prediction_time']}")
        print(f"   Confidence: {p['confidence_score']:.2%}")
        print(f"   Severity: {p['severity_level']}")
else:
    print(f"Error: {r.status_code}")
