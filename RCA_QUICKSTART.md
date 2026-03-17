# RCA System - Quick Start

## 🚀 Start the System (5 minutes)

### 1. Prepare Database
```bash
# Create/update RCA tables
python migrate_rca.py

# Add last_sync column if needed
python migrate_last_sync.py
```

Expected output: ✓ Migration completed successfully!

### 2. Start Backend
```bash
python main.py
```

Wait for: `INFO: Application startup complete`

### 3. Open Frontend
```
Browser: http://localhost:8000
```

You should see the dashboard with monitors list.

---

## 🎯 Use RCA Features (30 seconds)

### Sync Monitors & Fetch RCA Data

1. Click **"Sync Monitors from Site24x7"** button
2. Wait for green notification
3. Should show: `"Successfully synced N monitors and M RCA records"`

### View RCA for Any Monitor

1. In **Monitors** tab, click any **"View"** button
2. Modal opens showing:
   - Monitor metrics
   - Predictions
   - AI analysis
   - **↓ NEW: RCA Section Below ↓**
     - Incident overview
     - Root cause analysis
     - Contributing factors
     - Impact metrics
     - Resolution steps
     - Preventive actions

### See Last Sync Times

Monitor table shows:
- New **"Last Synced"** column
- ✓ Green (synced < 1 hour)
- ⚠ Yellow (synced 1-24 hours)
- ✗ Red (never synced or >24 hours)

---

## 📊 API Examples

### Get Latest RCA
```bash
curl http://localhost:8000/api/rca/monitor/1/latest
```

### Get RCA History
```bash
curl "http://localhost:8000/api/rca/monitor/1/history?limit=5"
```

### Get Critical Incidents
```bash
curl "http://localhost:8000/api/rca/summary/critical?hours=24"
```

### Get Recurring Issues
```bash
curl "http://localhost:8000/api/rca/monitor/1/recurring-issues?days=30"
```

---

## 📁 Key Files

### Backend RCA
- `src/rca/rca_service.py` - RCA logic
- `src/api/rca_routes.py` - API endpoints
- `src/database/models.py` - RCA table

### Frontend RCA  
- `static/js/rca-module.js` - Display component
- `static/css/rca-styles.css` - Styling
- `static/js/app.js` - Integration

### Database
- `migrate_rca.py` - Create RCA table
- `migrate_last_sync.py` - Add last_sync column

---

## ⚙️ Configuration

### Site24x7 API

Set environment variable:
```bash
export SITE24X7_API_KEY=your_api_key_here
```

Or add to `.env`:
```
SITE24X7_API_KEY=your_api_key_here
```

### Database

Default: SQLite `outage_prediction.db`

For PostgreSQL, update `config/settings.py`:
```python
DATABASE_URL = "postgresql://user:password@localhost/dbname"
```

---

## 🐛 Common Issues

### "No RCA data available"
**Fix**: Click sync button first

### "Last Synced: Never"  
**Fix**: Run `python migrate_last_sync.py`

### RCA endpoints return 404
**Fix**: Make sure backend is running (`python main.py`)

### Can't connect to Site24x7
**Fix**: Check API key in environment: `echo $SITE24X7_API_KEY`

---

## 📚 Full Documentation

- [RCA_IMPLEMENTATION.md](RCA_IMPLEMENTATION.md) - Complete technical docs
- [DEPLOYMENT_CHECKLIST.md](DEPLOYMENT_CHECKLIST.md) - Production checklist
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md) - All API endpoints

---

## ✅ Verification Checklist

Before production:

- [ ] Database migrations completed
- [ ] Backend starts without errors
- [ ] Frontend loads at http://localhost:8000
- [ ] Sync button shows RCA count
- [ ] Monitor list has "Last Synced" column
- [ ] Can click View and see RCA section
- [ ] API endpoints respond with 200 status
- [ ] No red errors in browser console

---

## 🎓 Understanding RCA Display

### Incident Overview
- **Type**: outage, degradation, error, timeout
- **Severity**: critical, high, medium, low
- **Status**: open, investigating, resolved, closed
- **Duration**: How long incident lasted

### Root Cause
- **Category**: Type of root cause (app_error, db_issue, network, etc.)
- **Description**: Detailed explanation

### Contributing Factors
- Specific metrics that led to incident
- Example: "High CPU usage", "Database query timeout"

### Impact Analysis
- **Affected Users**: How many users impacted
- **Failed Calls**: API calls that failed
- **Error Rate**: Percentage of failed requests

### Preventive Actions
- Recommendations to prevent recurrence
- Example: "Increase monitoring threshold", "Scale database"
- Based on root cause analysis

---

## 🔄 Workflow Example

```
Monday 9 AM - Service outage detected
              ↓
              Site24x7 creates incident
              ↓
Tuesday 9 AM - Team clicks "Sync Monitors"
              ↓
              RCA data fetched from Site24x7:
              - Root Cause: Database connection pool exhausted
              - Contributing Factor: High query traffic
              - Affected Services: API Gateway, Payment Service
              - Preventive Actions: Increase connection pool size
              ↓
              Team views RCA in system
              ↓
              Implements: Increase DB connections from 50 to 100
              ↓
              Problem resolved - prevents future occurrences
```

---

## 📞 Support

- Check logs: Backend terminal & Browser console (F12)
- Verify database: `python -c "from src.database.models import *; print('✓ Models loaded')"`
- Test API: `curl http://localhost:8000/api/status`

---

**Ready to use RCA! 🎉**

Next: Open browser, click sync, view your first RCA! 👇
