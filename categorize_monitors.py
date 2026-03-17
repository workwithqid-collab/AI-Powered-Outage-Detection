"""
Script to categorize all monitors in the database
"""
import sys
import os

root = os.path.abspath(os.path.dirname(__file__))
if root not in sys.path:
    sys.path.insert(0, root)

from src.database.database import SessionLocal
from src.database.models import Monitor
from src.utils.resource_categorization import detect_resource_category
from collections import defaultdict


def categorize_all_monitors():
    """Categorize all existing monitors based on their type and name"""
    db = SessionLocal()
    
    try:
        monitors = db.query(Monitor).all()
        
        print("\n" + "="*80)
        print("CATEGORIZING MONITORS")
        print("="*80)
        
        categorization_map = defaultdict(list)
        total_updated = 0
        
        for monitor in monitors:
            # Detect category
            category = detect_resource_category(monitor.monitor_type, monitor.name)
            
            # Update if different or not set
            if monitor.resource_category != category:
                monitor.resource_category = category
                db.add(monitor)
                total_updated += 1
            
            categorization_map[category].append(monitor)
            
            print(f"[OK] {monitor.name:40} -> [{category:18}] (Type: {monitor.monitor_type})")
        
        # Commit changes
        if total_updated > 0:
            db.commit()
            print(f"\n[OK] Updated {total_updated} monitors with categories")
        else:
            print("\n[OK] All monitors already categorized")
        
        # Print summary
        print("\n" + "="*80)
        print("CATEGORIZATION SUMMARY")
        print("="*80)
        
        for category in sorted(categorization_map.keys()):
            count = len(categorization_map[category])
            print(f"\n{category.upper()}: {count} resources")
        
        print(f"\nTotal: {len(monitors)} resources")
        print("="*80)
        
    finally:
        db.close()


if __name__ == "__main__":
    categorize_all_monitors()
