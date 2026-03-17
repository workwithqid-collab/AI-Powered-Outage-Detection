"""
Module initialization for database
"""
from src.database.database import engine
from src.database.models import Base

# Create all tables on import
Base.metadata.create_all(bind=engine)
