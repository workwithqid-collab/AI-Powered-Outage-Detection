# RCA Deployment Checklist

## Pre-Deployment Verification

- [x] **Database**
  - [x] RCA table created: `root_cause_analysis` 
  - [x] Monitor table updated: Added `last_sync` column
  - [x] Foreign keys configured: monitor_id → monitors.id
  - [x] Indexes added for performance
  
- [x] **Backend Code**
  - [x] `src/rca/rca_service.py` - RCA business logic (500+ lines)
  - [x] `src/rca/__init__.py` - Module initialization
  - [x] `src/api/rca_routes.py` - 5 REST endpoints
  - [x] `src/database/models.py` - RootCauseAnalysis model + Monitor.last_sync
  - [x] `src/monitoring/monitor_service.py` - Updated sync method
  - [x] `main.py` - RCA routes registered
  
- [x] **Frontend Code**
  - [x] `static/js/rca-module.js` - RCA display component (500+ lines)
  - [x] `static/css/rca-styles.css` - RCA styling (560+ lines)
  - [x] `static/js/app.js` - Updated to load RCA data
  - [x] `static/index.html` - RCA module and CSS references added
  - [x] `static/css/style.css` - Enhanced table and modal styles

## Deployment Steps

### Step 1: Database Setup

```bash
# Run RCA table creation
python migrate_rca.py
# Expected output:
# ✓ RCA table created successfully!
# ✓ Monitor.last_sync column present

# Add last_sync column if using existing database
python migrate_last_sync.py
# Expected output:
# ✓ Column 'last_sync' added successfully
```

### Step 2: Backend Startup

```bash
# Start the API server
python main.py

# Expected output in terminal:
# INFO:     Uvicorn running on http://0.0.0.0:8000
# INFO:     Application startup complete
```

Keep this terminal running while testing/using the application.

### Step 3: Frontend Verification

1. **Open Browser**:
   - Navigate to `http://localhost:8000`
   
2. **Verify Appearance**:
   - ✓ Dashboard shows monitors, predictions, reports cards
   - ✓ Monitors tab has columns: Name, Type, Status, Response Time, Availability, **Last Synced**, Actions
   - ✓ "Sync Monitors from Site24x7" button visible

3. **Test Monitor Sync**:
   - Click "Sync Monitors from Site24x7" button
   - Wait 3-5 seconds
   - Green notification: "Successfully synced N monitors and M RCA records"
   - Monitor table updates with sync timestamps

4. **View Monitor Details**:
   - Click "View" button on any monitor
   - Modal opens with:
     - Monitor info, metrics, predictions, AI analysis
     - **New**: RCA section at bottom
     - Shows: Incident overview, timeline, root cause, factors, impact, metrics, resolution, preventive actions

### Step 4: API Testing

Test RCA endpoints using curl or Postman:

```bash
# Health check
curl http://localhost:8000/api/status

# List monitors
curl http://localhost:8000/api/monitors/

# Get latest RCA for monitor 1
curl http://localhost:8000/api/rca/monitor/1/latest

# Get RCA history
curl "http://localhost:8000/api/rca/monitor/1/history?limit=5"

# Get critical incidents
curl "http://localhost:8000/api/rca/summary/critical?hours=24"
```

### Step 5: Run Tests (Optional)

```bash
# Run all tests
python -m pytest tests/test_api.py -v

# Run specific test
python -m pytest tests/test_api.py::TestHealthAndStatus -v

# Note: Some deprecation warnings are expected (not affecting functionality)
```

## File Checklist

### Created Files
- [x] `static/js/rca-module.js` - 400+ lines RCA UI component
- [x] `static/css/rca-styles.css` - 560+ lines styling
- [x] `src/rca/rca_service.py` - 500+ lines RCA service
- [x] `src/rca/__init__.py` - Package initialization
- [x] `src/api/rca_routes.py` - REST API endpoints
- [x] `migrate_rca.py` - Database migration
- [x] `migrate_last_sync.py` - Schema update
- [x] `RCA_IMPLEMENTATION.md` - Documentation
- [x] `DEPLOYMENT_CHECKLIST.md` - This file

### Modified Files
- [x] `src/database/models.py` - Added RootCauseAnalysis model + last_sync field
- [x] `src/database/database.py` - No changes needed (works with new models)
- [x] `src/monitoring/monitor_service.py` - Updated sync_monitors_from_site24x7()
- [x] `main.py` - Registered RCA routes
- [x] `static/index.html` - Included RCA resources
- [x] `static/js/app.js` - Enhanced monitor viewing  
- [x] `static/css/style.css` - Added table/modal enhancements

## Health Checks

### Backend Health

```bash
# Check if server is running
curl http://localhost:8000/api/status

# Expected response:
# {
#   "app_name": "Outage Prediction System",
#   "version": "1.0.0",
#   "status": "operational"
# }
```

### Frontend Health

1. **Check console for errors**:
   - Right-click > Inspect > Console tab
   - Should be no red errors
   - Some CORS preflight warnings are OK

2. **Check network requests**:
   - Network tab should show API calls succeeding (200 status)
   - RCA requests may return 200 for latest (or null data if not synced)

3. **Check localStorage**:
   - Application > Storage tab
   - Should have session data

### Database Health

```python
# Quick Python check
from src.database.database import engine
from sqlalchemy import inspect

inspector = inspect(engine)
tables = inspector.get_table_names()
print("Tables:", tables)

# Should include:
# - monitors
# - metric_readings
# - outages
# - outage_predictions
# - reports
# - alerts
# - root_cause_analysis  ← New!
```

## Rollback Plan

If issues occur:

### Quick Revert
```bash
# Stop server: Ctrl+C

# Revert frontend changes
# Edit static/index.html, static/js/app.js to remove RCA references
# (Or restore from git)

# Revert database (keep data):
# sqlite3 outage_prediction.db "ALTER TABLE monitors DROP COLUMN last_sync"
# (Note: RCA table will remain, won't cause issues)

# Restart backend
python main.py
```

### Full Restoration
```bash
# If major issues, restore from backup:
# 1. Stop the server
# 2. Replace database file from backup
# 3. Restore source files from git: git checkout src/ static/
# 4. Restart server
```

## Performance Notes

- **Initial Sync**: First sync may take 5-10 seconds depending on Site24x7 API
- **Subsequent Syncs**: 2-5 seconds (cached data, only new incidents fetched)
- **Frontend Performance**: Smooth animations even with large RCA sections
- **Database**: Optimized queries, indexes on frequently accessed columns

## Monitoring Post-Deployment

### Logs to Watch
```
✓ "Monitors synced successfully" - successful sync
✓ "RCA fetched for monitor" - successful RCA storage
✗ "Error fetching Site24x7 data" - API connection issue
✗ "Database error" - Data consistency issue
```

### Key Metrics
- Sync success rate
- RCA fetch rate
- Average response time for RCA endpoints
- Frontend load time with RCA section

## Support References

### Documentation Files
- [RCA_IMPLEMENTATION.md](RCA_IMPLEMENTATION.md) - Complete feature documentation
- [README.md](README.md) - General project info
- [API_DOCUMENTATION.md](API_DOCUMENTATION.md) - Full API reference

### Code References
- Backend: `src/rca/rca_service.py` - Main RCA logic
- Frontend: `static/js/rca-module.js` - UI rendering
- Routes: `src/api/rca_routes.py` - API endpoints
- Models: `src/database/models.py` - Database schema

### Troubleshooting
1. Check backend logs (server console)
2. Check frontend console (right-click > Inspect > Console)
3. Check database with: `sqlite3 outage_prediction.db ".tables"`
4. Make sure Site24x7 credentials are configured in environment

## Sign-Off

- [x] All files created
- [x] All files modified correctly
- [x] Database schema updated
- [x] RCA module integrated
- [x] API endpoints functional
- [x] Frontend displays RCA data
- [x] Tests updated (schema migration)
- [x] Documentation complete

**System Ready for Deployment** ✓

## Next Steps

1. **Deploy**:
   - Run Step 1-3 above
   - Test basic functionality
   - Monitor for 24 hours

2. **Enhance** (Optional):
   - Add more RCA analytics
   - Implement recommended actions automation
   - Add Slack notifications for critical RCAs

3. **Optimize**:
   - Add caching for frequent RCA queries
   - Implement RCA archival for old incidents
   - Add bulk RCA import from Site24x7 history
