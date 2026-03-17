#!/usr/bin/env python
"""Script to clean up monitors and re-sync from Site24x7"""

import asyncio
from src.database.database import SessionLocal
from src.monitoring.monitor_service import MonitoringService
from src.database.models import Monitor
from sqlalchemy import func

async def cleanup_and_sync():
    db = SessionLocal()
    try:
        # Re-sync from Site24x7
        print("=== Re-syncing monitors from Site24x7 ===")
        service = MonitoringService(db)
        result = await service.sync_monitors_from_site24x7()
        
        print(f"New monitors: {result.get('new', 0)}")
        print(f"Updated: {result.get('updated', 0)}")
        print(f"Removed: {result.get('removed', 0)}")
        
        # Check statistics
        total = db.query(func.count(Monitor.id)).scalar()
        empty = db.query(func.count(Monitor.id)).filter(
            (Monitor.url == '') | (Monitor.url.is_(None))
        ).scalar()
        with_url = total - empty
        
        print(f"\n=== Monitor Statistics ===")
        print(f"Total monitors: {total}")
        print(f"With URLs: {with_url}")
        print(f"Without URLs: {empty}")
        
        # Check for remaining duplicates by name
        duplicates = db.query(
            Monitor.name, func.count(Monitor.id).label('count')
        ).group_by(Monitor.name).having(
            func.count(Monitor.id) > 1
        ).all()
        
        if duplicates:
            print(f"\n=== Remaining Duplicates by Name: {len(duplicates)} ===")
            for name, count in duplicates[:5]:
                print(f"  {name}: {count} copies")
        else:
            print(f"\n=== No duplicate names found ===")
            
    finally:
        db.close()

if __name__ == "__main__":
    asyncio.run(cleanup_and_sync())
