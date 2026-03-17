"""
Script to identify and manage duplicate monitors
Provides recommendations and tools for data cleanup
"""
import sys
import os

root = os.path.abspath(os.path.dirname(__file__))
if root not in sys.path:
    sys.path.insert(0, root)

from src.database.database import SessionLocal
from src.database.models import Monitor, MetricReading, OutagePrediction, Outage
from collections import defaultdict
from datetime import datetime


def find_duplicate_groups():
    """Find and group duplicate monitors"""
    db = SessionLocal()
    
    try:
        monitors = db.query(Monitor).all()
        
        # Group by name
        name_groups = defaultdict(list)
        for monitor in monitors:
            if monitor.name:
                name_groups[monitor.name.lower()].append(monitor)
        
        # Get duplicates
        duplicates = {name: records for name, records in name_groups.items() if len(records) > 1}
        
        print("\n" + "="*80)
        print("DUPLICATE MONITOR MANAGEMENT")
        print("="*80)
        print(f"\nFound {len(duplicates)} duplicate monitor names\n")
        
        for name, records in sorted(duplicates.items())[:10]:  # Show first 10
            print(f"\nDuplicate: {name}")
            print(f"  Count: {len(records)} instances\n")
            
            for i, monitor in enumerate(records, 1):
                # Get associated data counts
                metrics_count = db.query(MetricReading).filter(
                    MetricReading.monitor_id == monitor.id
                ).count()
                outages_count = db.query(Outage).filter(
                    Outage.monitor_id == monitor.id
                ).count()
                predictions_count = db.query(OutagePrediction).filter(
                    OutagePrediction.monitor_id == monitor.id
                ).count()
                
                print(f"  [{i}] ID: {monitor.id} | Type: {monitor.monitor_type:20} | Status: {monitor.status}")
                print(f"      Monitor ID: {monitor.monitor_id}")
                print(f"      Data: {metrics_count} metrics, {outages_count} outages, {predictions_count} predictions")
                print(f"      URL: {monitor.url or 'N/A'}")
                print(f"      Created: {monitor.created_at.date()}")
        
        # Recommendations
        print("\n" + "="*80)
        print("RECOMMENDATIONS FOR HANDLING DUPLICATES")
        print("="*80)
        
        print("""
STEP 1: Review the duplicates above
  - Each group shows monitors with the same name but different types/IDs
  - Check if they represent the same resource or different sub-components

STEP 2: Decide on merge strategy
  Option A: Keep the AZURE-* resource type, remove SERVER/generic duplicates
  Option B: Keep the resource with most recent data/activity
  Option C: Manual review and decision per duplicate

STEP 3: For each duplicate group to merge:
  1. Choose which copy to KEEP (usually the Azure type)
  2. Migrate associated data to the KEEP record
  3. Update foreign keys in:
     - metric_readings
     - outages
     - outage_predictions
     - root_cause_analysis
  4. Delete the duplicate record

STEP 4: Running the merge
  A script is available to semi-automatically merge duplicates
  Use: python merge_duplicate_monitors.py --dry-run (to preview)
       python merge_duplicate_monitors.py --execute (to apply)

IMPORTANT: Always backup your database before running merges!
        """)
        
        print("="*80)
        print(f"\nTotal duplicates found: {len(duplicates)}")
        print(f"Total affected monitor records: {sum(len(records) for records in duplicates.values())}")
        print(f"Estimated data redundancy: {sum(len(records)-1 for records in duplicates.values())} duplicate records")
        print("="*80 + "\n")
        
    finally:
        db.close()


if __name__ == "__main__":
    find_duplicate_groups()
