#!/usr/bin/env python
"""
Database migration script for Root Cause Analysis (RCA) system
Creates RootCauseAnalysis table and ensures database schema is up to date
"""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.database.database import create_all_tables, engine
from src.database.models import Base, Monitor, RootCauseAnalysis
from sqlalchemy import inspect

def run_migration():
    """Run database migration for RCA system"""
    
    print("=" * 60)
    print("RCA Database Migration")
    print("=" * 60)
    
    # Inspect current tables
    inspector = inspect(engine)
    existing_tables = inspector.get_table_names()
    
    print("\nCurrent tables in database:")
    for table in existing_tables:
        print(f"  ✓ {table}")
    
    # Create all tables (includes RCA if not exists)
    print("\nCreating/updating tables...")
    try:
        Base.metadata.create_all(engine)
        print("✓ Database schema updated successfully")
    except Exception as e:
        print(f"✗ Error during migration: {e}")
        return False
    
    # Verify RCA table exists
    inspector = inspect(engine)
    existing_tables = inspector.get_table_names()
    
    print("\nUpdated tables in database:")
    for table in existing_tables:
        print(f"  ✓ {table}")
    
    if 'root_cause_analysis' in existing_tables:
        print("\n✓ RCA table created successfully!")
        
        # Show RCA table structure
        columns = inspector.get_columns('root_cause_analysis')
        print("\nRCA table columns:")
        for col in columns:
            print(f"  - {col['name']}: {col['type']}")
    else:
        print("\n✗ Warning: RCA table not found")
        return False
    
    # Verify Monitor table has last_sync column
    monitor_columns = {col['name']: col['type'] for col in inspector.get_columns('monitor')}
    if 'last_sync' in monitor_columns:
        print("\n✓ Monitor.last_sync column present")
    else:
        print("\n✗ Warning: Monitor.last_sync column not found")
        return False
    
    print("\n" + "=" * 60)
    print("Migration completed successfully!")
    print("=" * 60)
    return True

if __name__ == '__main__':
    success = run_migration()
    sys.exit(0 if success else 1)
