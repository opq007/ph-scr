"""
Database module for phone number persistence.

Handles SQLite database operations including schema creation,
CRUD operations, and queries.
"""

import sqlite3
from datetime import datetime
from typing import List, Optional, Dict, Any
from contextlib import contextmanager
from .models import PhoneNumber
from ..utils.logger import get_logger
from ..utils.exceptions import DatabaseError, ConnectionError, QueryError

logger = get_logger(__name__)


class PhoneDatabase:
    """Database manager for phone number records."""

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize the database connection.

        Args:
            config: Configuration dictionary with database settings

        Config keys:
            - db_path: Path to SQLite database file
            - auto_create: Automatically create tables if they don't exist
            - auto_migrate: Automatically run migrations
        """
        self.config = config
        self.db_path = config.get('db_path', 'phone_numbers.db')
        self.auto_create = config.get('auto_create', True)
        self.auto_migrate = config.get('auto_migrate', True)

        try:
            self.conn = sqlite3.connect(self.db_path)
            self.conn.row_factory = sqlite3.Row  # Enable column access by name

            if self.auto_create:
                self._create_tables()

            logger.info(f"PhoneDatabase initialized with db_path={self.db_path}")

        except sqlite3.Error as e:
            logger.error(f"Failed to connect to database: {e}")
            raise ConnectionError(f"Failed to connect to database: {e}")

    def _create_tables(self):
        """Create database tables and indexes if they don't exist."""
        try:
            cursor = self.conn.cursor()

            # Create phone_numbers table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS phone_numbers (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    country TEXT NOT NULL,
                    phone_number TEXT NOT NULL UNIQUE,
                    detail_url TEXT NOT NULL,
                    sms_count INTEGER NOT NULL,
                    is_qualified BOOLEAN NOT NULL,
                    collected_at TIMESTAMP NOT NULL,
                    updated_at TIMESTAMP NOT NULL
                )
            """)

            # Create indexes
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_phone_number ON phone_numbers(phone_number)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_is_qualified ON phone_numbers(is_qualified)")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_collected_at ON phone_numbers(collected_at)")

            self.conn.commit()
            logger.info("Database tables and indexes created/verified")

        except sqlite3.Error as e:
            logger.error(f"Failed to create tables: {e}")
            self.conn.rollback()
            raise DatabaseError(f"Failed to create tables: {e}")

    @contextmanager
    def transaction(self):
        """Context manager for database transactions."""
        try:
            yield self.conn
            self.conn.commit()
        except Exception as e:
            self.conn.rollback()
            logger.error(f"Transaction failed: {e}")
            raise

    def insert_or_update(self, phone_number: PhoneNumber) -> int:
        """
        Insert or update a phone number record (UPSERT).

        Args:
            phone_number: PhoneNumber object to insert or update

        Returns:
            ID of the inserted/updated record

        Raises:
            DatabaseError: If operation fails
        """
        try:
            cursor = self.conn.cursor()

            # Use INSERT OR REPLACE for UPSERT semantics
            cursor.execute("""
                INSERT OR REPLACE INTO phone_numbers (
                    country, phone_number, detail_url, sms_count, is_qualified,
                    collected_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                phone_number.country,
                phone_number.phone_number,
                phone_number.detail_url,
                phone_number.sms_count,
                phone_number.is_qualified,
                phone_number.collected_at.isoformat(),
                phone_number.updated_at.isoformat()
            ))

            self.conn.commit()

            record_id = cursor.lastrowid
            logger.debug(f"Saved phone number {phone_number.phone_number} with id={record_id}")

            return record_id

        except sqlite3.Error as e:
            logger.error(f"Failed to insert/update phone number: {e}")
            self.conn.rollback()
            raise DatabaseError(f"Failed to insert/update phone number: {e}")

    def get_by_phone_number(self, phone_number: str) -> Optional[PhoneNumber]:
        """
        Query a phone number record by phone number.

        Args:
            phone_number: Phone number to query

        Returns:
            PhoneNumber object if found, None otherwise

        Raises:
            DatabaseError: If query fails
        """
        try:
            cursor = self.conn.cursor()

            cursor.execute("""
                SELECT id, country, phone_number, detail_url, sms_count,
                       is_qualified, collected_at, updated_at
                FROM phone_numbers
                WHERE phone_number = ?
            """, (phone_number,))

            row = cursor.fetchone()

            if row:
                return self._row_to_phone_number(row)
            return None

        except sqlite3.Error as e:
            logger.error(f"Failed to query phone number: {e}")
            raise QueryError(f"Failed to query phone number: {e}")

    def get_all_qualified(self, limit: Optional[int] = None) -> List[PhoneNumber]:
        """
        Get all qualified phone numbers.

        Args:
            limit: Maximum number of records to return

        Returns:
            List of PhoneNumber objects sorted by updated_at DESC

        Raises:
            DatabaseError: If query fails
        """
        try:
            cursor = self.conn.cursor()

            query = """
                SELECT id, country, phone_number, detail_url, sms_count,
                       is_qualified, collected_at, updated_at
                FROM phone_numbers
                WHERE is_qualified = 1
                ORDER BY updated_at DESC
            """

            if limit is not None:
                query += f" LIMIT {limit}"

            cursor.execute(query)
            rows = cursor.fetchall()

            return [self._row_to_phone_number(row) for row in rows]

        except sqlite3.Error as e:
            logger.error(f"Failed to query qualified numbers: {e}")
            raise QueryError(f"Failed to query qualified numbers: {e}")

    def get_all(self, limit: Optional[int] = None) -> List[PhoneNumber]:
        """
        Get all phone numbers.

        Args:
            limit: Maximum number of records to return

        Returns:
            List of PhoneNumber objects sorted by updated_at DESC

        Raises:
            DatabaseError: If query fails
        """
        try:
            cursor = self.conn.cursor()

            query = """
                SELECT id, country, phone_number, detail_url, sms_count,
                       is_qualified, collected_at, updated_at
                FROM phone_numbers
                ORDER BY updated_at DESC
            """

            if limit is not None:
                query += f" LIMIT {limit}"

            cursor.execute(query)
            rows = cursor.fetchall()

            return [self._row_to_phone_number(row) for row in rows]

        except sqlite3.Error as e:
            logger.error(f"Failed to query all numbers: {e}")
            raise QueryError(f"Failed to query all numbers: {e}")

    def get_statistics(self) -> Dict[str, Any]:
        """
        Get database statistics.

        Returns:
            Dictionary with 'total_count', 'qualified_count', 'unqualified_count',
            'avg_sms_count', 'latest_update'

        Raises:
            DatabaseError: If query fails
        """
        try:
            cursor = self.conn.cursor()

            # Total count
            cursor.execute("SELECT COUNT(*) FROM phone_numbers")
            total_count = cursor.fetchone()[0]

            # Qualified count
            cursor.execute("SELECT COUNT(*) FROM phone_numbers WHERE is_qualified = 1")
            qualified_count = cursor.fetchone()[0]

            # Unqualified count
            unqualified_count = total_count - qualified_count

            # Average SMS count
            cursor.execute("SELECT AVG(sms_count) FROM phone_numbers")
            avg_sms_count = cursor.fetchone()[0] or 0

            # Latest update
            cursor.execute("SELECT MAX(updated_at) FROM phone_numbers")
            latest_update = cursor.fetchone()[0]

            return {
                'total_count': total_count,
                'qualified_count': qualified_count,
                'unqualified_count': unqualified_count,
                'avg_sms_count': round(avg_sms_count, 2),
                'latest_update': latest_update
            }

        except sqlite3.Error as e:
            logger.error(f"Failed to get statistics: {e}")
            raise QueryError(f"Failed to get statistics: {e}")

    def delete_old_records(self, days: int) -> int:
        """
        Delete records older than specified days.

        Args:
            days: Number of days threshold

        Returns:
            Number of deleted records

        Raises:
            DatabaseError: If operation fails
        """
        try:
            cursor = self.conn.cursor()

            cursor.execute("""
                DELETE FROM phone_numbers
                WHERE updated_at < datetime('now', '-' || ? || ' days')
            """, (days,))

            deleted_count = cursor.rowcount
            self.conn.commit()

            logger.info(f"Deleted {deleted_count} records older than {days} days")
            return deleted_count

        except sqlite3.Error as e:
            logger.error(f"Failed to delete old records: {e}")
            self.conn.rollback()
            raise DatabaseError(f"Failed to delete old records: {e}")

    def _row_to_phone_number(self, row: sqlite3.Row) -> PhoneNumber:
        """
        Convert database row to PhoneNumber object.

        Args:
            row: Database row

        Returns:
            PhoneNumber object
        """
        return PhoneNumber(
            id=row['id'],
            country=row['country'],
            phone_number=row['phone_number'],
            detail_url=row['detail_url'],
            sms_count=row['sms_count'],
            is_qualified=bool(row['is_qualified']),
            collected_at=datetime.fromisoformat(row['collected_at']),
            updated_at=datetime.fromisoformat(row['updated_at'])
        )

    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
        logger.info("PhoneDatabase closed")