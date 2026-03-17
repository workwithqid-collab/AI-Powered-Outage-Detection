#!/usr/bin/env python
"""
Migration script to add last_sync column to monitors table
"""

import sys
from pathlib import Path
import sqlite3

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

def add_last_sync_column():
    """Add last_sync column to monitors table if it doesn't exist"""
    
    db_path = Path("outage_prediction.db")
    
    if not db_path.exists():
        print("Database file not found. It will be created with the new schema on next run.")
        return True
    
    print("=" * 60)
    print("Adding last_sync column to monitors table")
    print("=" * 60)
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check if column already exists
        cursor.execute("PRAGMA table_info(monitors)")
        columns = [row[1] for row in cursor.fetchall()]
        
        if 'last_sync' in columns:
            print("✓ Column 'last_sync' already exists")
            conn.close()
            return True
        
        # Add the column
        print("Adding 'last_sync' column...")
        cursor.execute("""
            ALTER TABLE monitors 
            ADD COLUMN last_sync DATETIME
        """)
        conn.commit()
        
        # Verify
        cursor.execute("PRAGMA table_info(monitors)")
        columns = {row[1]: row[2] for row in cursor.fetchall()}
        
        if 'last_sync' in columns:
            print(f"✓ Column 'last_sync' added successfully (type: {columns['last_sync']})")
        else:
            print("✗ Failed to add column")
            conn.close()
            return False
        
        conn.close()
        print("\n" + "=" * 60)
        print("Migration completed successfully!")
        print("=" * 60)
        return True
        
    except sqlite3.OperationalError as e:
        print(f"✗ Database error: {e}")
        return False
    except Exception as e:
        print(f"✗ Error: {e}")
        return False

if __name__ == '__main__':
    success = add_last_sync_column()
    sys.exit(0 if success else 1)
