"""
Database module providing CRUD operations for all database tables.

This module exports the main storage service classes that serve as the interface
for all database operations. Individual database utility functions are not exported.
"""

from typing import Optional, Type

from src.server.database.storage import (
    DatabaseStorageService,
    IStorage,
    RedisCachedStorageService,
)

# Default concrete implementation to use
default_storage_class: Type[IStorage] = DatabaseStorageService


# Factory function to get the storage service
def get_storage_service(db_path: str, redis_url: Optional[str] = None) -> IStorage:
    """
    Factory function to get the appropriate storage service.

    Args:
        db_path: Path to the SQLite database
        redis_url: Optional Redis URL for cached implementation

    Returns:
        An IStorage implementation
    """
    if redis_url:
        # Return Redis-cached implementation
        base_storage = DatabaseStorageService(db_path)
        return RedisCachedStorageService(base_storage, redis_url)

    # Return default implementation
    return DatabaseStorageService(db_path)
