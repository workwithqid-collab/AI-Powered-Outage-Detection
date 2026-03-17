import requests

# Test basic database connectivity
print('Testing database connectivity...')
r = requests.get('http://localhost:8000/api/monitors/', timeout=5)
print(f'Monitors endpoint: {r.status_code}')
if r.status_code == 200:
    data = r.json()
    print(f'Monitors count: {data["count"]}')
else:
    print(f'Error: {r.text}')
