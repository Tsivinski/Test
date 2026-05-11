"""
Automated database backup system
"""

import os
import shutil
import sqlite3
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional

from src.config import DB_FILE

class DatabaseBackup:
    """Automated database backup system"""
    
    def __init__(self, backup_dir: str = None, max_backups: int = 10):
        if backup_dir is None:
            from src.config import BACKUPS_DIR
            backup_dir = str(BACKUPS_DIR)
        self.backup_dir = Path(backup_dir)
        self.max_backups = max_backups
        self.db_file = Path(DB_FILE)
        self._running = False
        self._thread = None
        
        # Create backup directory
        self.backup_dir.mkdir(parents=True, exist_ok=True)
    
    def create_backup(self, suffix: Optional[str] = None) -> str:
        """
        Create a database backup
        
        Args:
            suffix: Optional suffix for backup filename
            
        Returns:
            Path to the created backup file
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        if suffix:
            backup_name = f"checks_backup_{timestamp}_{suffix}.db"
        else:
            backup_name = f"checks_backup_{timestamp}.db"
        
        backup_path = self.backup_dir / backup_name
        
        try:
            # Create backup using SQLite backup API
            source_conn = sqlite3.connect(self.db_file)
            backup_conn = sqlite3.connect(backup_path)
            
            source_conn.backup(backup_conn)
            
            source_conn.close()
            backup_conn.close()
            
            # Verify backup integrity
            self._verify_backup(backup_path)
            
            print(f"✅ Database backup created: {backup_path}")
            return str(backup_path)
            
        except Exception as e:
            print(f"❌ Backup failed: {e}")
            # Clean up failed backup
            if backup_path.exists():
                backup_path.unlink()
            raise
    
    def _verify_backup(self, backup_path: Path) -> bool:
        """Verify backup file integrity"""
        try:
            conn = sqlite3.connect(backup_path)
            cursor = conn.cursor()
            
            # Check if main tables exist
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]
            
            required_tables = ['companies', 'users', 'checks', 'model_versions']
            missing_tables = [table for table in required_tables if table not in tables]
            
            if missing_tables:
                raise Exception(f"Missing tables in backup: {missing_tables}")
            
            # Check data integrity
            cursor.execute("PRAGMA integrity_check")
            result = cursor.fetchone()[0]
            
            if result != "ok":
                raise Exception(f"Backup integrity check failed: {result}")
            
            conn.close()
            return True
            
        except Exception as e:
            print(f"❌ Backup verification failed: {e}")
            return False
    
    def cleanup_old_backups(self):
        """Remove old backups, keeping only the most recent ones"""
        try:
            backup_files = list(self.backup_dir.glob("checks_backup_*.db"))
            backup_files.sort(key=lambda x: x.stat().st_mtime, reverse=True)
            
            if len(backup_files) > self.max_backups:
                files_to_remove = backup_files[self.max_backups:]
                for file_path in files_to_remove:
                    file_path.unlink()
                    print(f"🗑️ Removed old backup: {file_path.name}")
                    
        except Exception as e:
            print(f"❌ Cleanup failed: {e}")
    
    def list_backups(self) -> List[dict]:
        """List all available backups"""
        backups = []
        
        try:
            for backup_file in self.backup_dir.glob("checks_backup_*.db"):
                stat = backup_file.stat()
                backups.append({
                    'filename': backup_file.name,
                    'path': str(backup_file),
                    'size': stat.st_size,
                    'created': datetime.fromtimestamp(stat.st_mtime),
                    'size_mb': round(stat.st_size / (1024 * 1024), 2)
                })
            
            # Sort by creation time (newest first)
            backups.sort(key=lambda x: x['created'], reverse=True)
            
        except Exception as e:
            print(f"❌ Failed to list backups: {e}")
        
        return backups
    
    def restore_backup(self, backup_path: str) -> bool:
        """
        Restore database from backup
        
        Args:
            backup_path: Path to backup file
            
        Returns:
            True if restore was successful
        """
        try:
            backup_file = Path(backup_path)
            if not backup_file.exists():
                raise Exception(f"Backup file not found: {backup_path}")
            
            # Verify backup before restore
            if not self._verify_backup(backup_file):
                raise Exception("Backup verification failed")
            
            # Create backup of current database
            current_backup = self.create_backup("before_restore")
            print(f"📦 Current database backed up to: {current_backup}")
            
            # Restore from backup
            shutil.copy2(backup_file, self.db_file)
            
            # Verify restored database
            if not self._verify_backup(self.db_file):
                # Restore from current backup if verification fails
                shutil.copy2(current_backup, self.db_file)
                raise Exception("Restored database verification failed, restored from current backup")
            
            print(f"✅ Database restored from: {backup_path}")
            return True
            
        except Exception as e:
            print(f"❌ Restore failed: {e}")
            return False
    
    def start_auto_backup(self, interval_hours: int = 24):
        """Start automatic backup in background thread"""
        if self._running:
            print("⚠️ Auto backup already running")
            return
        
        self._running = True
        self._thread = threading.Thread(
            target=self._auto_backup_loop,
            args=(interval_hours,),
            daemon=True
        )
        self._thread.start()
        print(f"🔄 Auto backup started (every {interval_hours} hours)")
    
    def stop_auto_backup(self):
        """Stop automatic backup"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)
        print("⏹️ Auto backup stopped")
    
    def _auto_backup_loop(self, interval_hours: int):
        """Background loop for automatic backups"""
        while self._running:
            try:
                # Create backup
                self.create_backup("auto")
                
                # Cleanup old backups
                self.cleanup_old_backups()
                
                # Wait for next backup
                time.sleep(interval_hours * 3600)
                
            except Exception as e:
                print(f"❌ Auto backup error: {e}")
                time.sleep(3600)  # Wait 1 hour before retry

# Global backup instance
backup_system = DatabaseBackup()

def create_backup(suffix: Optional[str] = None) -> str:
    """Create a database backup"""
    return backup_system.create_backup(suffix)

def list_backups() -> List[dict]:
    """List all available backups"""
    return backup_system.list_backups()

def restore_backup(backup_path: str) -> bool:
    """Restore database from backup"""
    return backup_system.restore_backup(backup_path)

def start_auto_backup(interval_hours: int = 24):
    """Start automatic backup"""
    backup_system.start_auto_backup(interval_hours)

def stop_auto_backup():
    """Stop automatic backup"""
    backup_system.stop_auto_backup()
