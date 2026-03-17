"""
Check database for duplicate monitors and provide resource segregation insights
"""
import sys
import os

root = os.path.abspath(os.path.dirname(__file__))
if root not in sys.path:
    sys.path.insert(0, root)

from src.database.database import SessionLocal
from src.database.models import Monitor
from collections import defaultdict


def check_duplicates_and_categorize():
    """Check for duplicates and show resource categorization"""
    db = SessionLocal()
    
    try:
        # Get all monitors
        monitors = db.query(Monitor).all()
        
        print("\n" + "="*80)
        print("DATABASE DUPLICATE MONITOR ANALYSIS")
        print("="*80)
        
        # Check for duplicates
        monitor_names = defaultdict(list)
        monitor_urls = defaultdict(list)
        monitor_ids = defaultdict(list)
        
        for monitor in monitors:
            if monitor.name:
                monitor_names[monitor.name.lower()].append(monitor)
            if monitor.url:
                monitor_urls[monitor.url.lower()].append(monitor)
            if monitor.monitor_id:
                monitor_ids[monitor.monitor_id].append(monitor)
        
        # Report duplicates
        duplicates_found = False
        
        print("\n1. DUPLICATE MONITOR NAMES:")
        for name, records in sorted(monitor_names.items()):
            if len(records) > 1:
                duplicates_found = True
                print(f"\n   [WARNING] '{name}' appears {len(records)} times:")
                for rec in records:
                    print(f"      - ID: {rec.id}, Monitor ID: {rec.monitor_id}, Type: {rec.monitor_type}, Status: {rec.status}")
        
        if not duplicates_found:
            print("   [OK] No duplicate names found")
        
        print("\n2. DUPLICATE MONITOR IDs (Site24x7 IDs):")
        dup_ids_found = False
        for mon_id, records in sorted(monitor_ids.items()):
            if len(records) > 1:
                dup_ids_found = True
                print(f"\n   [WARNING] ID '{mon_id}' appears {len(records)} times:")
                for rec in records:
                    print(f"      - DB ID: {rec.id}, Name: {rec.name}, Type: {rec.monitor_type}")
        
        if not dup_ids_found:
            print("   [OK] No duplicate Site24x7 IDs found")
        
        print("\n3. DUPLICATE URLs:")
        dup_urls_found = False
        for url, records in sorted(monitor_urls.items()):
            if len(records) > 1:
                dup_urls_found = True
                print(f"\n   [WARNING] URL '{url}' appears {len(records)} times:")
                for rec in records:
                    print(f"      - ID: {rec.id}, Name: {rec.name}, Type: {rec.monitor_type}")
        
        if not dup_urls_found:
            print("   [OK] No duplicate URLs found")
        
        # Resource categorization
        print("\n" + "="*80)
        print("CURRENT RESOURCE CATEGORIZATION")
        print("="*80)
        
        categories = defaultdict(list)
        uncategorized = []
        
        for monitor in monitors:
            mon_type = monitor.monitor_type.lower() if monitor.monitor_type else "unknown"
            mon_name = monitor.name.lower() if monitor.name else ""
            
            # Improved categorization based on name and type
            category = "Other"
            
            if "vm" in mon_name or mon_type in ["vm", "server"]:
                category = "Virtual Machines"
            elif "sql" in mon_name or "database" in mon_name or mon_type in ["database", "sql"]:
                category = "SQL Servers / Databases"
            elif "app service" in mon_name or "app" in mon_name or mon_type in ["app", "web"]:
                category = "App Services"
            elif "gateway" in mon_name or "apim" in mon_name or mon_type in ["gateway", "api"]:
                category = "Gateways / API"
            elif "storage" in mon_name or mon_type in ["storage", "blob"]:
                category = "Storage Accounts"
            elif "cache" in mon_name or "redis" in mon_name or mon_type in ["cache", "redis"]:
                category = "Cache Services"
            elif "lb" in mon_name or "load" in mon_name or mon_type in ["lb", "loadbalancer"]:
                category = "Load Balancers"
            elif "function" in mon_name or "logic" in mon_name or mon_type in ["function", "logic"]:
                category = "Serverless / Functions"
            elif "cdn" in mon_name or "front door" in mon_name or mon_type in ["cdn", "frontdoor"]:
                category = "CDN / Front Door"
            
            if category != "Other":
                categories[category].append(monitor)
            else:
                uncategorized.append(monitor)
        
        print(f"\nTotal Monitors: {len(monitors)}\n")
        
        for category in sorted(categories.keys()):
            monitors_in_cat = categories[category]
            print(f"\n{category}: {len(monitors_in_cat)} resources")
            for mon in monitors_in_cat:
                print(f"  - [{mon.monitor_type if mon.monitor_type else 'unknown'}] {mon.name} ({mon.status})")
        
        if uncategorized:
            print(f"\n[OTHER] Other/Uncategorized: {len(uncategorized)} resources")
            for mon in uncategorized:
                print(f"  - [{mon.monitor_type if mon.monitor_type else 'unknown'}] {mon.name} ({mon.status})")
        
        # Recommendations
        print("\n" + "="*80)
        print("RECOMMENDATIONS FOR RESOURCE SEGREGATION")
        print("="*80)
        
        print("""
[OK] Add a 'resource_category' field to Monitor model with values:
  - vm (Virtual Machines)
  - sql_server (SQL Servers)
  - app_service (App Services)
  - gateway (Gateways/APIM)
  - storage (Storage Accounts)
  - cache (Cache Services)
  - load_balancer (Load Balancers)
  - serverless (Functions/Logic Apps)
  - cdn (CDN/Front Door)
  - other (Other resources)

[OK] Update the UI to show filters for each category
[OK] Update database.py to add the new field
[OK] Update monitor sync to auto-detect category from resource name/type
        """)
        
        print("="*80)
        
    finally:
        db.close()


if __name__ == "__main__":
    check_duplicates_and_categorize()
