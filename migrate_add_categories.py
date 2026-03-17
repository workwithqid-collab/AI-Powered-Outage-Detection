"""
Database migration script to add resource_category column to monitors table
"""
import sqlite3
import sys
import os

root = os.path.abspath(os.path.dirname(__file__))

# Path to your database - uses the same path as SQLAlchemy
# From settings: sqlite:///./outage_prediction.db
DB_PATH = os.path.join(root, "outage_prediction.db")

def migrate_add_resource_category():
    """Add resource_category column to monitors table"""
    
    try:
        conn = sqlite3.connect(DB_PATH)
        cursor = conn.cursor()
        
        print(f"\nMigrating database: {DB_PATH}")
        print("="*60)
        
        # Check if column already exists
        cursor.execute("PRAGMA table_info(monitors)")
        columns = [col[1] for col in cursor.fetchall()]
        
        if 'resource_category' in columns:
            print("[OK] Column 'resource_category' already exists")
            conn.close()
            return True
        
        print("[ACTION] Adding 'resource_category' column to monitors table...")
        
        # Add the new column
        cursor.execute("""
            ALTER TABLE monitors 
            ADD COLUMN resource_category VARCHAR DEFAULT 'other'
        """)
        conn.commit()
        
        print("[OK] Column added successfully")
        print("[ACTION] Creating index for resource_category...")
        
        # Create index for performance
        cursor.execute("""
            CREATE INDEX idx_resource_category 
            ON monitors(resource_category)
        """)
        conn.commit()
        
        print("[OK] Index created successfully")
        print("\n" + "="*60)
        print("Migration completed successfully!")
        print("="*60 + "\n")
        
        conn.close()
        return True
        
    except sqlite3.OperationalError as e:
        print(f"[ERROR] Database error: {e}")
        return False
    except Exception as e:
        print(f"[ERROR] Unexpected error: {e}")
        return False


if __name__ == "__main__":
    success = migrate_add_resource_category()
    sys.exit(0 if success else 1)
