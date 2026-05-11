"""
Database optimization module for PDF Check Auth Bot.
"""
import sqlite3
from typing import List, Dict, Any
from pathlib import Path

from src.monitoring.logging import get_logger
from src.db.connection_pool import get_db_connection

logger = get_logger(__name__)


class DatabaseOptimizer:
    """Database optimization utilities."""
    
    def __init__(self):
        self.indexes = [
            # Checks table indexes
            {
                'name': 'idx_checks_company_id',
                'table': 'checks',
                'columns': ['company_id'],
                'description': 'Index for company_id lookups'
            },
            {
                'name': 'idx_checks_user_id',
                'table': 'checks',
                'columns': ['user_id'],
                'description': 'Index for user_id lookups'
            },
            {
                'name': 'idx_checks_issuer_bank',
                'table': 'checks',
                'columns': ['issuer_bank'],
                'description': 'Index for bank filtering'
            },
            {
                'name': 'idx_checks_authenticity',
                'table': 'checks',
                'columns': ['authenticity'],
                'description': 'Index for authenticity filtering'
            },
            {
                'name': 'idx_checks_created_at',
                'table': 'checks',
                'columns': ['created_at'],
                'description': 'Index for date-based queries'
            },
            {
                'name': 'idx_checks_label',
                'table': 'checks',
                'columns': ['label'],
                'description': 'Index for label filtering'
            },
            {
                'name': 'idx_checks_composite_company_date',
                'table': 'checks',
                'columns': ['company_id', 'created_at'],
                'description': 'Composite index for company date queries'
            },
            {
                'name': 'idx_checks_composite_bank_auth',
                'table': 'checks',
                'columns': ['issuer_bank', 'authenticity'],
                'description': 'Composite index for bank and authenticity filtering'
            },
            
            # Users table indexes
            {
                'name': 'idx_users_telegram_id',
                'table': 'users',
                'columns': ['telegram_id'],
                'description': 'Index for telegram_id lookups'
            },
            {
                'name': 'idx_users_company_id',
                'table': 'users',
                'columns': ['company_id'],
                'description': 'Index for company_id lookups'
            },
            
            # Companies table indexes
            {
                'name': 'idx_companies_name',
                'table': 'companies',
                'columns': ['name'],
                'description': 'Index for company name lookups'
            },
            
            # Model versions table indexes
            {
                'name': 'idx_model_versions_active',
                'table': 'model_versions',
                'columns': ['is_active'],
                'description': 'Index for active model lookups'
            },
            {
                'name': 'idx_model_versions_created_at',
                'table': 'model_versions',
                'columns': ['created_at'],
                'description': 'Index for model version date queries'
            }
        ]
    
    def create_indexes(self) -> Dict[str, Any]:
        """Create all database indexes."""
        results = {
            'created': [],
            'skipped': [],
            'errors': []
        }
        
        logger.info("Starting database index creation...")
        
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                
                for index in self.indexes:
                    try:
                        # Check if index already exists
                        cursor.execute("""
                            SELECT name FROM sqlite_master 
                            WHERE type='index' AND name=?
                        """, (index['name'],))
                        
                        if cursor.fetchone():
                            results['skipped'].append(index['name'])
                            logger.info(f"Index {index['name']} already exists, skipping")
                            continue
                        
                        # Create index
                        columns_str = ', '.join(index['columns'])
                        create_sql = f"""
                            CREATE INDEX {index['name']} 
                            ON {index['table']} ({columns_str})
                        """
                        
                        cursor.execute(create_sql)
                        results['created'].append(index['name'])
                        logger.info(f"Created index: {index['name']} on {index['table']}({columns_str})")
                        
                    except Exception as e:
                        error_msg = f"Failed to create index {index['name']}: {e}"
                        results['errors'].append(error_msg)
                        logger.error(error_msg)
                
                conn.commit()
                logger.info(f"Index creation completed: {len(results['created'])} created, {len(results['skipped'])} skipped, {len(results['errors'])} errors")
                
        except Exception as e:
            logger.error(f"Database index creation failed: {e}")
            results['errors'].append(f"Database error: {e}")
        
        return results
    
    def analyze_database(self) -> Dict[str, Any]:
        """Analyze database for optimization opportunities."""
        analysis = {
            'table_stats': {},
            'index_usage': {},
            'query_plans': {},
            'recommendations': []
        }
        
        logger.info("Starting database analysis...")
        
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                
                # Get table statistics
                cursor.execute("""
                    SELECT name FROM sqlite_master 
                    WHERE type='table' AND name NOT LIKE 'sqlite_%'
                """)
                
                tables = cursor.fetchall()
                
                for table in tables:
                    table_name = table[0]
                    
                    # Get row count
                    cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                    row_count = cursor.fetchone()[0]
                    
                    # Get table info
                    cursor.execute(f"PRAGMA table_info({table_name})")
                    columns = cursor.fetchall()
                    
                    analysis['table_stats'][table_name] = {
                        'row_count': row_count,
                        'columns': len(columns),
                        'column_info': columns
                    }
                
                # Get index information
                cursor.execute("""
                    SELECT name, tbl_name, sql FROM sqlite_master 
                    WHERE type='index' AND name NOT LIKE 'sqlite_%'
                """)
                
                indexes = cursor.fetchall()
                for index in indexes:
                    index_name, table_name, sql = index
                    analysis['index_usage'][index_name] = {
                        'table': table_name,
                        'sql': sql
                    }
                
                # Generate recommendations
                analysis['recommendations'] = self._generate_recommendations(analysis)
                
        except Exception as e:
            logger.error(f"Database analysis failed: {e}")
            analysis['error'] = str(e)
        
        return analysis
    
    def _generate_recommendations(self, analysis: Dict[str, Any]) -> List[str]:
        """Generate optimization recommendations based on analysis."""
        recommendations = []
        
        # Check for tables without indexes
        for table_name, stats in analysis['table_stats'].items():
            if stats['row_count'] > 1000:  # Large tables should have indexes
                has_indexes = any(
                    index_info['table'] == table_name 
                    for index_info in analysis['index_usage'].values()
                )
                
                if not has_indexes:
                    recommendations.append(
                        f"Table '{table_name}' has {stats['row_count']} rows but no indexes. "
                        f"Consider adding indexes for frequently queried columns."
                    )
        
        # Check for missing composite indexes
        if 'checks' in analysis['table_stats']:
            recommendations.append(
                "Consider adding composite indexes for common query patterns like "
                "(company_id, created_at) or (issuer_bank, authenticity)."
            )
        
        # Check for potential performance issues
        for table_name, stats in analysis['table_stats'].items():
            if stats['row_count'] > 10000:
                recommendations.append(
                    f"Table '{table_name}' is large ({stats['row_count']} rows). "
                    f"Consider partitioning or archiving old data."
                )
        
        return recommendations
    
    def optimize_database(self) -> Dict[str, Any]:
        """Perform database optimization."""
        results = {
            'analysis': {},
            'indexes_created': {},
            'optimization_applied': []
        }
        
        logger.info("Starting database optimization...")
        
        try:
            # Analyze current state
            results['analysis'] = self.analyze_database()
            
            # Create indexes
            results['indexes_created'] = self.create_indexes()
            
            # Apply additional optimizations
            with get_db_connection() as conn:
                cursor = conn.cursor()
                
                # Update table statistics
                cursor.execute("ANALYZE")
                results['optimization_applied'].append("Updated table statistics")
                
                # Optimize database
                cursor.execute("VACUUM")
                results['optimization_applied'].append("Vacuumed database")
                
                conn.commit()
                
        except Exception as e:
            logger.error(f"Database optimization failed: {e}")
            results['error'] = str(e)
        
        return results
    
    def get_query_plan(self, query: str) -> Dict[str, Any]:
        """Get query execution plan."""
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                
                # Get query plan
                cursor.execute(f"EXPLAIN QUERY PLAN {query}")
                plan = cursor.fetchall()
                
                return {
                    'query': query,
                    'plan': plan,
                    'steps': len(plan)
                }
                
        except Exception as e:
            logger.error(f"Failed to get query plan: {e}")
            return {'error': str(e)}
    
    def check_index_usage(self) -> Dict[str, Any]:
        """Check index usage statistics."""
        usage_stats = {}
        
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                
                # Get all indexes
                cursor.execute("""
                    SELECT name, tbl_name FROM sqlite_master 
                    WHERE type='index' AND name NOT LIKE 'sqlite_%'
                """)
                
                indexes = cursor.fetchall()
                
                for index_name, table_name in indexes:
                    # Note: SQLite doesn't provide detailed index usage stats
                    # This is a placeholder for future implementation
                    usage_stats[index_name] = {
                        'table': table_name,
                        'usage_count': 'N/A (SQLite limitation)',
                        'last_used': 'N/A'
                    }
                
        except Exception as e:
            logger.error(f"Failed to check index usage: {e}")
            usage_stats['error'] = str(e)
        
        return usage_stats


def optimize_database():
    """Convenience function to optimize the database."""
    optimizer = DatabaseOptimizer()
    return optimizer.optimize_database()


def create_indexes():
    """Convenience function to create database indexes."""
    optimizer = DatabaseOptimizer()
    return optimizer.create_indexes()


def analyze_database():
    """Convenience function to analyze the database."""
    optimizer = DatabaseOptimizer()
    return optimizer.analyze_database()
