import requests
import json
from datetime import datetime

BASE = 'http://localhost:8000'

print('\n' + '=' * 60)
print('   SYSTEM HEALTH CHECK')
print('=' * 60 + '\n')

tests = [
    ('API Status', '/api/status'),
    ('Monitors', '/api/monitors/'),
    ('Predictions', '/api/predictions/'),
    ('Reports', '/api/reports/'),
    ('RCA Summary', '/api/rca/summary/critical?hours=24'),
    ('Frontend', '/static/index.html'),
    ('RCA Module JS', '/static/js/rca-module.js'),
    ('RCA Styles CSS', '/static/css/rca-styles.css'),
]

passed = 0
failed_tests = []

for name, endpoint in tests:
    try:
        r = requests.get(BASE + endpoint, timeout=5)
        if r.status_code == 200:
            print(f'✅ {name}: OK ({r.status_code})')
            try:
                data = r.json()
                if isinstance(data, dict) and 'count' in data:
                    print(f'   └─ Objects: {data["count"]}')
            except:
                pass
            passed += 1
        else:
            print(f'❌ {name}: HTTP {r.status_code}')
            failed_tests.append(name)
    except Exception as e:
        print(f'❌ {name}: {type(e).__name__}: {str(e)[:40]}')
        failed_tests.append(name)

print('\n' + '-' * 60)
print(f'RESULTS: {passed}/{len(tests)} tests passed')

if passed == len(tests):
    print('📊 System Status: ✅ FULLY OPERATIONAL')
elif passed >= len(tests) * 0.8:
    print(f'📊 System Status: ⚠️  PARTIAL ({passed}/{len(tests)})')
else:
    print(f'📊 System Status: ❌ ISSUES ({passed}/{len(tests)})')

if failed_tests:
    print(f'\nFailed Components: {", ".join(failed_tests)}')

print('=' * 60 + '\n')

# Frontend Load Test
print('FRONTEND VERIFICATION:')
try:
    r = requests.get(BASE + '/static/index.html')
    html = r.text
    checks = [
        ('RCA CSS loaded', 'rca-styles.css' in html),
        ('RCA JS loaded', 'rca-module.js' in html),
        ('jQuery included', 'jquery' in html.lower()),
        ('FontAwesome included', 'fontawesome' in html.lower()),
    ]
    for check_name, result in checks:
        icon = '✅' if result else '⚠️'
        print(f'  {icon} {check_name}')
except Exception as e:
    print(f'  ❌ Error checking frontend: {e}')

print('\n')
