import requests
from datetime import datetime

# Get predictions
r = requests.get('http://localhost:8000/api/predictions/?hours=48&limit=5', timeout=5)
if r.status_code == 200:
    data = r.json()
    print(f"Total Predictions: {data['count']}")
    if data['predictions']:
        print(f"\nLatest 5 Predictions:")
        for p in data['predictions'][:5]:
            print(f"  - {p['monitor_name']}: {p['prediction_time']} | Confidence: {p['confidence_score']}")
            print(f"    Contributing Factors: {str(p['contributing_factors'])[:100]}")
else:
    print(f"Error: {r.status_code}")
