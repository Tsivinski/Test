"""
Database connection pool for PDF Check Auth Bot.
"""
import sqlite3
import threading
from contextlib import contextmanager
from typing import Generator, Optional, Union
from queue import Queue, Empty
import time

# Optional PostgreSQL support
try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    from psycopg2.pool import SimpleConnectionPool
    PSYCOPG2_AVAILABLE = True
except ImportError:
    PSYCOPG2_AVAILABLE = False

from src.config import (
    DB_TYPE, DB_FILE, DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD,
    DB_POOL_SIZE, DB_POOL_OVERFLOW, DB_POOL_TIMEOUT
)
from src.monitoring.logging import get_logger
from src.monitoring.metrics import track_db_query

logger = get_logger(__name__)


class ConnectionPool:
    """Database connection pool with thread safety."""
    
    def __init__(self):
        self.pool_size = DB_POOL_SIZE
        self.max_overflow = DB_POOL_OVERFLOW
        self.timeout = DB_POOL_TIMEOUT
        
        self._pool = Queue(maxsize=self.pool_size)
        self._overflow = Queue(maxsize=self.max_overflow)
        self._lock = threading.Lock()
        self._created_connections = 0
        self._active_connections = 0
        
        logger.info(f"Initialized connection pool: size={self.pool_size}, overflow={self.max_overflow}")
    
    def _create_connection(self) -> Union[sqlite3.Connection, 'psycopg2.extensions.connection']:
        """Create a new database connection."""
        try:
            if DB_TYPE == "postgresql" and PSYCOPG2_AVAILABLE:
                # PostgreSQL connection
                conn = psycopg2.connect(
                    host=DB_HOST,
                    port=DB_PORT,
                    database=DB_NAME,
                    user=DB_USER,
                    password=DB_PASSWORD,
                    cursor_factory=RealDictCursor
                )
                return conn
            else:
                # SQLite connection
                conn = sqlite3.connect(DB_FILE, timeout=30)
                conn.row_factory = sqlite3.Row
                
                # Optimize SQLite settings
                conn.execute("PRAGMA journal_mode=WAL")
                conn.execute("PRAGMA synchronous=NORMAL")
                conn.execute("PRAGMA cache_size=10000")
                conn.execute("PRAGMA temp_store=MEMORY")
                conn.execute("PRAGMA mmap_size=268435456")
                
                logger.debug("Created new SQLite connection")
                return conn
                
        except Exception as e:
            logger.error(f"Failed to create database connection: {e}")
            raise
    
    def get_connection(self) -> sqlite3.Connection:
        """Get a connection from the pool."""
        try:
            # Try to get from main pool first
            try:
                conn = self._pool.get_nowait()
                logger.debug("Got connection from main pool")
                return conn
            except Empty:
                pass
            
            # Try to get from overflow pool
            try:
                conn = self._overflow.get_nowait()
                logger.debug("Got connection from overflow pool")
                return conn
            except Empty:
                pass
            
            # Create new connection if under limit
            with self._lock:
                if self._created_connections < self.pool_size + self.max_overflow:
                    conn = self._create_connection()
                    self._created_connections += 1
                    self._active_connections += 1
                    logger.debug(f"Created new connection (total: {self._created_connections})")
                    return conn
                else:
                    # Wait for a connection to become available
                    conn = self._pool.get(timeout=self.timeout)
                    logger.debug("Got connection after waiting")
                    return conn
                    
        except Empty:
            logger.error("Timeout waiting for database connection")
            raise Exception("Database connection timeout")
        except Exception as e:
            logger.error(f"Failed to get database connection: {e}")
            raise
    
    def return_connection(self, conn: sqlite3.Connection):
        """Return a connection to the pool."""
        try:
            # Reset connection state
            conn.rollback()
            
            # Try to return to main pool first
            try:
                self._pool.put_nowait(conn)
                logger.debug("Returned connection to main pool")
                return
            except:
                pass
            
            # Try overflow pool
            try:
                self._overflow.put_nowait(conn)
                logger.debug("Returned connection to overflow pool")
                return
            except:
                pass
            
            # Close connection if pools are full
            conn.close()
            with self._lock:
                self._created_connections -= 1
                self._active_connections -= 1
            logger.debug("Closed connection (pools full)")
            
        except Exception as e:
            logger.error(f"Failed to return connection: {e}")
            try:
                conn.close()
            except:
                pass
    
    def close_all(self):
        """Close all connections in the pool."""
        with self._lock:
            # Close main pool connections
            while not self._pool.empty():
                try:
                    conn = self._pool.get_nowait()
                    conn.close()
                except:
                    pass
            
            # Close overflow pool connections
            while not self._overflow.empty():
                try:
                    conn = self._overflow.get_nowait()
                    conn.close()
                except:
                    pass
            
            self._created_connections = 0
            self._active_connections = 0
            
        logger.info("Closed all database connections")


# Global connection pool instance
_connection_pool: Optional[ConnectionPool] = None
_pool_lock = threading.Lock()


def get_connection_pool() -> ConnectionPool:
    """Get the global connection pool instance."""
    global _connection_pool
    
    if _connection_pool is None:
        with _pool_lock:
            if _connection_pool is None:
                _connection_pool = ConnectionPool()
    
    return _connection_pool


@contextmanager
def get_db_connection() -> Generator[sqlite3.Connection, None, None]:
    """Context manager for database connections."""
    pool = get_connection_pool()
    conn = None
    
    try:
        conn = pool.get_connection()
        yield conn
    except Exception as e:
        if conn:
            conn.rollback()
        logger.error(f"Database operation failed: {e}")
        raise
    finally:
        if conn:
            pool.return_connection(conn)


@track_db_query("SELECT", "checks")
def execute_query(query: str, params: tuple = (), fetch: str = "all") -> list:
    """Execute a database query with connection pooling."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        
        if fetch == "all":
            return cursor.fetchall()
        elif fetch == "one":
            return cursor.fetchone()
        elif fetch == "many":
            return cursor.fetchmany()
        else:
            conn.commit()
            return cursor.lastrowid


@track_db_query("INSERT", "checks")
def execute_insert(query: str, params: tuple = ()) -> int:
    """Execute an INSERT query and return the last row ID."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        conn.commit()
        return cursor.lastrowid


@track_db_query("UPDATE", "checks")
def execute_update(query: str, params: tuple = ()) -> int:
    """Execute an UPDATE query and return the number of affected rows."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        conn.commit()
        return cursor.rowcount


@track_db_query("DELETE", "checks")
def execute_delete(query: str, params: tuple = ()) -> int:
    """Execute a DELETE query and return the number of affected rows."""
    with get_db_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        conn.commit()
        return cursor.rowcount


def close_connection_pool():
    """Close the global connection pool."""
    global _connection_pool
    
    if _connection_pool:
        _connection_pool.close_all()
        _connection_pool = None
        logger.info("Connection pool closed")