import requests
import time
from datetime import datetime

print("Running new predictions with 120 second timeout...")
try:
    r_post = requests.post('http://localhost:8000/api/predictions/predict-all', timeout=120)
    print(f"POST Response: {r_post.status_code}")
    print(f"Response Body: {r_post.json()}")
except requests.exceptions.Timeout:
    print("Timeout! Waiting 10 seconds before fetching results...")
    time.sleep(10)

# Wait for database commit
print("\nWaiting 2 seconds for database to commit...")
time.sleep(2)

# Get predictions
print("\nFetching latest predictions...")
try:
    r_get = requests.get('http://localhost:8000/api/predictions/?hours=1&limit=10', timeout=5)
    if r_get.status_code == 200:
        data = r_get.json()
        print(f"\nTotal Predictions (last 1 hour): {data['count']}")
        if data['predictions']:
            print(f"\nLatest Predictions:")
            for p in data['predictions'][:5]:
                print(f"  - {p['monitor_name']}: Confidence: {p['confidence_score']}")
    else:
        print(f"Error: {r_get.status_code}")
except Exception as e:
    print(f"Error: {e}")
