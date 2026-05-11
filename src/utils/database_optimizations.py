"""
Утилиты для оптимизации производительности базы данных.
"""
import time
import logging
from typing import Dict, List, Any, Optional
from contextlib import contextmanager

from src.db.connection_pool import get_db_connection
from src.monitoring.logging import get_logger

logger = get_logger(__name__)


class DatabaseOptimizer:
    """Класс для оптимизации производительности базы данных."""
    
    def __init__(self):
        self.optimization_stats = {
            'queries_analyzed': 0,
            'slow_queries_found': 0,
            'indexes_created': 0,
            'optimizations_applied': 0
        }
    
    def analyze_slow_queries(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Анализ медленных запросов (только для PostgreSQL).
        
        Args:
            limit: Максимальное количество запросов для анализа
            
        Returns:
            Список медленных запросов
        """
        from src.config import DB_TYPE
        
        if DB_TYPE != 'postgresql':
            logger.warning("Slow query analysis is only available for PostgreSQL")
            return []
        
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                
                # Запрос для анализа медленных запросов
                query = """
                SELECT 
                    query,
                    calls,
                    total_time,
                    mean_time,
                    rows,
                    100.0 * shared_blks_hit / nullif(shared_blks_hit + shared_blks_read, 0) AS hit_percent
                FROM pg_stat_statements 
                WHERE mean_time > 100  -- Запросы дольше 100ms
                ORDER BY mean_time DESC 
                LIMIT %s
                """
                
                cursor.execute(query, (limit,))
                results = cursor.fetchall()
                
                slow_queries = []
                for row in results:
                    slow_queries.append({
                        'query': row[0][:200] + '...' if len(row[0]) > 200 else row[0],
                        'calls': row[1],
                        'total_time': row[2],
                        'mean_time': row[3],
                        'rows': row[4],
                        'hit_percent': row[5]
                    })
                
                self.optimization_stats['queries_analyzed'] += len(results)
                self.optimization_stats['slow_queries_found'] += len(slow_queries)
                
                logger.info(f"Found {len(slow_queries)} slow queries")
                return slow_queries
        except Exception as e:
            logger.error(f"Error analyzing slow queries: {e}")
            return []
    
    def suggest_indexes(self, query: str) -> List[str]:
        """
        Предложение индексов для запроса.
        
        Args:
            query: SQL запрос для анализа
            
        Returns:
            Список предложенных индексов
        """
        suggestions = []

        # Простой анализ запроса для предложения индексов
        query_lower = query.lower()
        
        # Анализ WHERE условий
        if 'where' in query_lower:
            if 'company_id' in query_lower:
                suggestions.append("CREATE INDEX IF NOT EXISTS idx_checks_company_id ON checks(company_id)")
            
            if 'created_at' in query_lower:
                suggestions.append("CREATE INDEX IF NOT EXISTS idx_checks_created_at ON checks(created_at)")
            
            if 'authenticity' in query_lower:
                suggestions.append("CREATE INDEX IF NOT EXISTS idx_checks_authenticity ON checks(authenticity)")
            
            if 'user_id' in query_lower:
                suggestions.append("CREATE INDEX IF NOT EXISTS idx_checks_user_id ON checks(user_id)")
        
        # Анализ JOIN'ов
        if 'join' in query_lower:
            if 'companies' in query_lower and 'checks' in query_lower:
                suggestions.append("CREATE INDEX IF NOT EXISTS idx_checks_company_created ON checks(company_id, created_at)")
        
        # Анализ ORDER BY
        if 'order by' in query_lower:
            if 'created_at' in query_lower:
                suggestions.append("CREATE INDEX IF NOT EXISTS idx_checks_created_at_desc ON checks(created_at DESC)")

        return suggestions

    def create_suggested_indexes(self, suggestions: List[str]) -> Dict[str, Any]:
        """
        Создание предложенных индексов.
        
        Args:
            suggestions: Список SQL команд для создания индексов
            
        Returns:
            Результат создания индексов
        """
        results = {
            'created': 0,
            'failed': 0,
            'errors': []
        }
        
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                
                for suggestion in suggestions:
                    try:
                        cursor.execute(suggestion)
                        conn.commit()
                        results['created'] += 1
                        self.optimization_stats['indexes_created'] += 1
                        logger.info(f"Created index: {suggestion}")
                    except Exception as e:
                        results['failed'] += 1
                        results['errors'].append(str(e))
                        logger.warning(f"Failed to create index: {suggestion}, error: {e}")
                
        except Exception as e:
            logger.error(f"Error creating indexes: {e}")
            results['errors'].append(str(e))
        
        return results
    
    def analyze_table_stats(self) -> Dict[str, Any]:
        """
        Анализ статистики таблиц.
        
        Returns:
            Статистика таблиц
        """
        from src.config import DB_TYPE
        
        if DB_TYPE != 'postgresql':
            logger.warning("Table stats analysis is only available for PostgreSQL")
            return {}
        
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                
                # Получение статистики таблиц
                query = """
                SELECT 
                    schemaname,
                    tablename,
                    n_tup_ins as inserts,
                    n_tup_upd as updates,
                    n_tup_del as deletes,
                    n_live_tup as live_tuples,
                    n_dead_tup as dead_tuples,
                    last_vacuum,
                    last_autovacuum,
                    last_analyze,
                    last_autoanalyze
                FROM pg_stat_user_tables
                ORDER BY n_live_tup DESC
                """
                
                cursor.execute(query)
                results = cursor.fetchall()
                
                table_stats = {}
                for row in results:
                    table_stats[row[1]] = {
                        'inserts': row[2],
                        'updates': row[3],
                        'deletes': row[4],
                        'live_tuples': row[5],
                        'dead_tuples': row[6],
                        'last_vacuum': row[7],
                        'last_autovacuum': row[8],
                        'last_analyze': row[9],
                        'last_autoanalyze': row[10]
                    }
                
                return table_stats
                
        except Exception as e:
            logger.error(f"Error analyzing table stats: {e}")
            return {}
    
    def vacuum_analyze_tables(self) -> Dict[str, Any]:
        """
        Выполнение VACUUM ANALYZE для оптимизации таблиц.
        
        Returns:
            Результат выполнения VACUUM ANALYZE
        """
        from src.config import DB_TYPE
        
        if DB_TYPE != 'postgresql':
            logger.warning("VACUUM ANALYZE is only available for PostgreSQL")
            return {}
        
        try:
            with get_db_connection() as conn:
                cursor = conn.cursor()
                
                # Получение списка таблиц
                cursor.execute("""
                    SELECT tablename 
                    FROM pg_tables 
                    WHERE schemaname = 'public'
                """)
                tables = cursor.fetchall()
                
                results = {
                    'vacuumed_tables': 0,
                    'errors': []
                }
                
                for table in tables:
                    table_name = table[0]
                    try:
                        cursor.execute(f"VACUUM ANALYZE {table_name}")
                        results['vacuumed_tables'] += 1
                        logger.info(f"VACUUM ANALYZE completed for {table_name}")
                    except Exception as e:
                        results['errors'].append(f"{table_name}: {str(e)}")
                        logger.warning(f"VACUUM ANALYZE failed for {table_name}: {e}")
                
                conn.commit()
                return results
                
        except Exception as e:
            logger.error(f"Error running VACUUM ANALYZE: {e}")
            return {'errors': [str(e)]}
    
    def get_optimization_stats(self) -> Dict[str, Any]:
        """Получение статистики оптимизации."""
        return self.optimization_stats.copy()
    
    def reset_optimization_stats(self):
        """Сброс статистики оптимизации."""
        self.optimization_stats = {
            'queries_analyzed': 0,
            'slow_queries_found': 0,
            'indexes_created': 0,
            'optimizations_applied': 0
        }


# Глобальный экземпляр оптимизатора
db_optimizer = DatabaseOptimizer()


def analyze_database_performance() -> Dict[str, Any]:
    """
    Комплексный анализ производительности базы данных.
    
    Returns:
        Результат анализа производительности
    """
    results = {
        'slow_queries': db_optimizer.analyze_slow_queries(),
        'table_stats': db_optimizer.analyze_table_stats(),
        'optimization_stats': db_optimizer.get_optimization_stats()
    }
    
    return results


def optimize_database() -> Dict[str, Any]:
    """
    Автоматическая оптимизация базы данных.
    
    Returns:
        Результат оптимизации
    """
    results = {
        'vacuum_results': db_optimizer.vacuum_analyze_tables(),
        'optimization_stats': db_optimizer.get_optimization_stats()
    }
    
    return results