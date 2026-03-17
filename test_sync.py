import requests
import time
from datetime import datetime

print('Testing Monitor Sync...')
start_time = time.time()
try:
    r = requests.post('http://localhost:8000/api/monitors/sync', timeout=300)  # 5 minute timeout
    sync_time = time.time() - start_time
    print(f'Sync completed in {sync_time:.1f} seconds')
    print(f'Status: {r.status_code}')
    if r.status_code == 200:
        data = r.json()
        print(f'Synced: {data.get("synced_count", 0)} monitors')
        print(f'RCA fetched: {data.get("rca_fetched_count", 0)} records')
    else:
        print(f'Error: {r.text}')
except Exception as e:
    print(f'Sync failed: {e}')
