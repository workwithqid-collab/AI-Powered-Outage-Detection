# Root Cause Analysis (RCA) System - Implementation Guide

## Overview

The system now includes a comprehensive **Root Cause Analysis (RCA)** system that fetches incident data from Site24x7, stores it in a structured database format, and displays it through an enhanced frontend interface.

## What's New

### 1. **Database Schema**

#### New Table: `root_cause_analysis`
Stores detailed incident analysis following Site24x7 standards:

```
- id (Primary Key)
- monitor_id (Foreign Key → monitors)
- incident_id (Site24x7 incident ID)
- incident_type (outage, degradation, error, timeout)
- severity (critical, high, medium, low)
- start_time / end_time (DateTime)
- duration_minutes (Float)
- root_cause_category (app_error, db_issue, network, resource_exhaustion, config, third_party)
- root_cause_description (Text explanation)
- contributing_factors (JSON array)
- affected_services (JSON array)
- affected_users_count
- api_calls_failed / api_calls_succeeded
- error_rate_percent
- resolution_steps (JSON array)
- resolved_by
- resolution_notes
- preventive_actions (JSON array)
- preventive_alerts_implemented
- peak_cpu_usage / peak_memory_usage / peak_response_time_ms
- min_availability_percent
- status (open, investigating, resolved, closed)
- is_recurring (Boolean)
- created_at / updated_at
```

#### Enhanced Table: `monitors`
Added field:
- `last_sync` (DateTime) - Tracks when monitor was last synced from Site24x7

### 2. **Backend Services**

#### New Module: `src/rca/rca_service.py`
Comprehensive RCA management service with:

**Key Methods:**
- `fetch_and_store_rca_for_monitor(monitor_id)`: Main entry point for fetching and storing RCA data
- `_parse_site24x7_incident_to_rca(incident, monitor_id)`: Converts Site24x7 incident format to RCA structure
- `_map_root_cause_category(reason_text)`: Classifies incidents into standard categories
- `_extract_contributing_factors(incident)`: Identifies factors from metrics
- `_suggest_preventive_actions(incident)`: Generates AI-powered recommendations
- `get_rca_summary(rca)`: Formats RCA data for API responses

**Features:**
- ✅ Atomicity: All RCA operations wrapped in database transactions
- ✅ SOLID: Single Responsibility - focuses only on RCA logic
- ✅ Site24x7 Integration: Maps incident data to standard RCA format
- ✅ Error Handling: Graceful fallbacks and logging

#### New API Routes: `src/api/rca_routes.py`

**Endpoints:**

1. **`GET /api/rca/monitor/{monitor_id}/latest`**
   - Returns latest RCA for a monitor
   - Response includes: monitor_name, last_sync, complete RCA summary

2. **`GET /api/rca/monitor/{monitor_id}/history?limit=10`**
   - Returns historical RCAs for pattern analysis
   - Useful for identifying recurring issues

3. **`GET /api/rca/{rca_id}`**
   - Detailed view of specific RCA record
   - All fields including metrics snapshot

4. **`GET /api/rca/monitor/{monitor_id}/recurring-issues?days=30`**
   - Pattern detection across historical data
   - Groups by root_cause_category
   - Shows frequency and trending

5. **`GET /api/rca/summary/critical?hours=24`**
   - Critical incidents summary
   - Calculates total downtime
   - Reports affected users
   - Groups by root cause

#### Enhanced Monitor Sync
`src/monitoring/monitor_service.py` - `sync_monitors_from_site24x7()`:
- Now returns: `{"synced": int, "rca_fetched": int}`
- Sets `last_sync` timestamp on every sync
- Fetches RCA data within atomic transaction

### 3. **Frontend Components**

#### New RCA Module: `static/js/rca-module.js`
Comprehensive RCA UI components:

**Functions:**
- `loadMonitorRCAData(monitor_id)`: Main loader for RCA section
- `buildRCADetailView(rca)`: Formats detailed RCA card display
- `buildRCAHistoryView(rcas)`: Lists historical incidents
- `buildRecurringPatternsView(patterns)`: Shows recurring issue patterns

**Display Features:**
- Incident Overview (type, severity, status, duration)
- Timeline (start/end with formatted timestamps)
- Root Cause Analysis (category badge + description)
- Contributing Factors (bullet list)
- Impact Analysis (affected users, failed calls, error rates)
- Peak Metrics (CPU, memory, response time, availability)
- Resolution Details (steps, resolved by, notes)
- Preventive Actions (color-coded recommendations)
- Recurring Issue Alert
- RCA History (last 5 incidents)
- Recurring Patterns (last 30 days)

#### New RCA Styles: `static/css/rca-styles.css`
Professional styling matching Site24x7 dashboard:
- **560+ lines** of CSS
- Responsive grid layouts
- Color-coded severity levels
- Animated cards and transitions
- Mobile-responsive design
- Print-friendly styles

#### Updated Frontend Files
- `static/index.html`: Includes RCA CSS and JS modules
- `static/js/app.js`: Enhanced monitor display with RCA integration
  - Updated sync notification to show RCA count
  - Added "Last Synced" column to monitor list
  - Visual sync indicators (✓ green, ⚠ yellow, ✗ red)
  - RCA section loads in monitor detail modal

### 4. **Database Migrations**

#### `migrate_rca.py`
Creates RCA table and verifies schema:
- Checks for existing tables
- Creates all tables with relationships
- Verifies column structure
- Displays migration summary

#### `migrate_last_sync.py`
Adds `last_sync` column to existing `monitors` table:
- Handles existing databases
- Skips if column already exists
- Provides detailed migration feedback

## How It Works

### Synchronization Flow

```
1. User clicks "Sync Monitors" button
   ↓
2. Frontend calls: POST /api/monitors/sync
   ↓
3. Monitor Service:
   - Fetches monitors from Site24x7 API
   - Updates each monitor record
   - Sets: monitor.last_sync = now
   ↓
4. RCA Service (per monitor):
   - Fetches incident data from Site24x7
   - Parses to RCA structure
   - Classifies root cause
   - Extracts factors & services
   - Generates preventive actions
   - Stores in atomic transaction
   ↓
5. API Response: {"synced_count": N, "rca_fetched_count": M}
   ↓
6. Frontend updates:
   - Monitor list with new last_sync times
   - Refresh RCA display if viewing monitor details
```

### RCA Display Flow

```
1. User clicks "View" on a monitor
   ↓
2. Modal loads with:
   - Monitor metrics
   - Predictions
   - AI analysis
   - RCA section (loading placeholder)
   ↓
3. JavaScript calls: GET /api/rca/monitor/{id}/latest
   ↓
4. Returns:
   - Latest RCA data (or null if never synced)
   - Last sync timestamp
   ↓
5. RCA Module renders:
   - Incident overview card
   - Timeline visualization
   - Root cause analysis section
   - Contributing factors
   - Impact metrics
   - Peak metrics snapshot
   - Resolution details
   - Preventive actions
   - History (if multiple incidents)
   - Recurring patterns (if recurring)
```

## Usage Guide

### Setting Up

1. **Run Database Migrations** (if needed):
```bash
# Create RCA table
python migrate_rca.py

# Add last_sync column to existing monitors
python migrate_last_sync.py
```

2. **Start the Backend**:
```bash
python main.py
```

3. **Access Frontend**:
   - Navigate to `http://localhost:8000`
   - Should see monitors list with "Last Synced" column

### Using RCA Features

1. **Sync Monitors with RCA Data**:
   - Click "Sync Monitors from Site24x7" button
   - Wait for sync to complete
   - View notification showing synced count + RCA count
   - Monitor list updates with new sync timestamps

2. **View RCA for a Monitor**:
   - Click "View" button on any monitor
   - Modal opens with monitor details
   - Scroll down to RCA section
   - View:
     - Latest incident details
     - Root cause analysis
     - Contributing factors
     - Preventive actions
     - Historical incidents (if multiple)
     - Recurring issue patterns

3. **Interpret RCA Data**:
   - **Root Cause Category**: Indicates type of issue (app_error, db_issue, etc.)
   - **Contributing Factors**: Metrics or conditions that led to incident
   - **Affecting Services**: Which components were impacted
   - **Preventive Actions**: Recommended steps to prevent recurrence
   - **Recurring Status**: ⚡ Alert if issue has occurred multiple times

### API Usage Examples

```bash
# Get latest RCA for monitor
curl http://localhost:8000/api/rca/monitor/1/latest

# Get RCA history (last 5 incidents)
curl "http://localhost:8000/api/rca/monitor/1/history?limit=5"

# Get specific RCA record
curl http://localhost:8000/api/rca/1

# Get recurring issues analysis
curl "http://localhost:8000/api/rca/monitor/1/recurring-issues?days=30"

# Get critical incidents summary
curl "http://localhost:8000/api/rca/summary/critical?hours=24"
```

## Architecture Highlights

### SOLID Principles

- **Single Responsibility**: Each class has one job
  - `RCAService`: Handles RCA logic only
  - `rca_routes`: Exposes RCA endpoints only
  - Database models: Define schema only

- **Open/Closed**: Easy to extend without modifying
  - New RCA providers can be added
  - New analysis methods can be plugged in
  - Frontend components are modular

- **Liskov Substitution**: Consistent interfaces
  - RCA endpoints follow REST conventions
  - Response formats are standardized

- **Interface Segregation**: Focused interfaces
  - Front-end consumes specific RCA endpoints
  - Back-end provides minimal, focused APIs

- **Dependency Inversion**: Depends on abstractions
  - Service layer abstracts database operations
  - Routes depend on services, not implementations

### Atomicity

All RCA operations maintain database consistency:
```python
with db.begin():  # Transaction Context
    # All operations succeed or all rollback
    monitor.last_sync = sync_timestamp
    rca_service.fetch_and_store_rca_for_monitor(monitor.id)
```

### Error Handling

- Missing Site24x7 data handled gracefully
- Partial sync doesn't break entire operation
- Frontend shows "No RCA data available" if not synced
- Logs capture all errors for debugging

## Performance Considerations

- RCA data fetched lazily (only when needed)
- Frontend animations are GPU-accelerated
- Modal scrolling optimized for large RCA sections
- API responses include pagination support

## Future Enhancements

1. **Advanced Analytics**:
   - Machine learning for root cause prediction
   - Automated incident correlation
   - Trend analysis and forecasting

2. **Enhanced UI**:
   - Timeline visualization with incident markers
   - Interactive metrics graphs
   - Export RCA reports

3. **Integration**:
   - Slack notifications for critical RCAs
   - PagerDuty escalation based on recurring issues
   - Runbook automation integration

4. **Data Management**:
   - RCA archive for long-term storage
   - Bulk import from historical Site24x7 data
   - RCA comparison tools

## Troubleshooting

### "No RCA data available" Message

**Cause**: Monitor hasn't been synced from Site24x7 yet
**Solution**: Click "Sync Monitors from Site24x7" button

### "Last Synced" Shows "Never synced"

**Cause**: Using old database without migration
**Solution**: Run `python migrate_last_sync.py`

### RCA Endpoints Return 404

**Cause**: Backend not started or wrong URL
**Solution**: Verify `python main.py` is running and routes are registered

### Deprecation Warnings in Tests

**Cause**: Minor SQLAlchemy and FastAPI deprecations
**Impact**: None - tests still pass
**Fix**: Will be updated in future maintenance

## Summary

The RCA system provides:
- ✅ **Complete incident analysis** from Site24x7
- ✅ **Structured storage** in normalized database
- ✅ **Professional display** matching Site24x7 style
- ✅ **REST API** for programmatic access
- ✅ **SOLID architecture** for maintainability
- ✅ **Atomic operations** for data consistency
- ✅ **Responsive frontend** for all devices
- ✅ **Comprehensive documentation** for users

All components follow best practices for production systems.
