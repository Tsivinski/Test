"""
User service for Telegram bot.
"""
from typing import Dict, Any, Optional, List
from datetime import datetime

from src.monitoring.logging import get_logger
from src.db.connection_pool import execute_query, execute_insert, execute_update
from src.config import SUPER_ADMIN_TELEGRAM_ID

logger = get_logger(__name__)


class UserService:
    """Service for user management."""
    
    async def get_user_by_telegram_id(self, telegram_id: int) -> Optional[Dict[str, Any]]:
        """Get user by Telegram ID."""
        try:
            query = """
                SELECT u.*, c.name as company_name 
                FROM users u 
                LEFT JOIN companies c ON u.company_id = c.id 
                WHERE u.telegram_id = ?
            """
            result = execute_query(query, (telegram_id,), fetch="one")
            
            if result:
                return dict(result)
            return None
            
        except Exception as e:
            logger.error(f"Failed to get user by telegram_id: {e}")
            return None
    
    async def create_user(self, telegram_id: int, company_id: int, username: str = None, first_name: str = None) -> Dict[str, Any]:
        """Create new user."""
        try:
            query = """
                INSERT INTO users (telegram_id, company_id, username, first_name, created_at)
                VALUES (?, ?, ?, ?, ?)
            """
            user_id = execute_insert(query, (
                telegram_id, 
                company_id, 
                username, 
                first_name, 
                datetime.now()
            ))
            
            return {
                'id': user_id,
                'telegram_id': telegram_id,
                'company_id': company_id,
                'username': username,
                'first_name': first_name,
                'created_at': datetime.now()
            }
            
        except Exception as e:
            logger.error(f"Failed to create user: {e}")
            raise
    
    async def update_user(self, user_id: int, **kwargs) -> bool:
        """Update user information."""
        try:
            # Build dynamic update query
            set_clauses = []
            values = []
            
            for key, value in kwargs.items():
                if key in ['username', 'first_name', 'last_name', 'company_id']:
                    set_clauses.append(f"{key} = ?")
                    values.append(value)
            
            if not set_clauses:
                return False
            
            query = f"UPDATE users SET {', '.join(set_clauses)} WHERE id = ?"
            values.append(user_id)
            
            rows_affected = execute_update(query, tuple(values))
            return rows_affected > 0
            
        except Exception as e:
            logger.error(f"Failed to update user: {e}")
            return False
    
    async def is_admin(self, telegram_id: int) -> bool:
        """Check if user is admin."""
        return telegram_id == SUPER_ADMIN_TELEGRAM_ID
    
    async def get_user_checks(self, user_id: int, limit: int = 50) -> List[Dict[str, Any]]:
        """Get user's checks."""
        try:
            query = """
                SELECT * FROM checks 
                WHERE user_id = ? 
                ORDER BY created_at DESC 
                LIMIT ?
            """
            results = execute_query(query, (user_id, limit), fetch="all")
            
            return [dict(row) for row in results]
            
        except Exception as e:
            logger.error(f"Failed to get user checks: {e}")
            return []
    
    async def get_user_statistics(self, user_id: int) -> Dict[str, Any]:
        """Get user statistics."""
        try:
            # Total checks
            total_query = "SELECT COUNT(*) as total FROM checks WHERE user_id = ?"
            total_result = execute_query(total_query, (user_id,), fetch="one")
            total_checks = total_result['total'] if total_result else 0
            
            # Authentic checks
            auth_query = "SELECT COUNT(*) as authentic FROM checks WHERE user_id = ? AND authenticity = 1"
            auth_result = execute_query(auth_query, (user_id,), fetch="one")
            authentic_checks = auth_result['authentic'] if auth_result else 0
            
            # Fake checks
            fake_checks = total_checks - authentic_checks
            
            # Authenticity rate
            authenticity_rate = (authentic_checks / total_checks * 100) if total_checks > 0 else 0
            
            # Top banks
            banks_query = """
                SELECT issuer_bank, COUNT(*) as count 
                FROM checks 
                WHERE user_id = ? AND issuer_bank IS NOT NULL 
                GROUP BY issuer_bank 
                ORDER BY count DESC 
                LIMIT 5
            """
            banks_result = execute_query(banks_query, (user_id,), fetch="all")
            top_banks = [(row['issuer_bank'], row['count']) for row in banks_result]
            
            return {
                'total_checks': total_checks,
                'authentic_checks': authentic_checks,
                'fake_checks': fake_checks,
                'authenticity_rate': authenticity_rate,
                'top_banks': top_banks
            }
            
        except Exception as e:
            logger.error(f"Failed to get user statistics: {e}")
            return {}
    
    async def get_dashboard_data(self, user_id: int) -> Dict[str, Any]:
        """Get dashboard data for user."""
        try:
            # Get user info
            user = await self.get_user_by_telegram_id(user_id)
            if not user:
                return {}
            
            # Get last check date
            last_check_query = """
                SELECT created_at FROM checks 
                WHERE user_id = ? 
                ORDER BY created_at DESC 
                LIMIT 1
            """
            last_check_result = execute_query(last_check_query, (user_id,), fetch="one")
            last_check_date = last_check_result['created_at'] if last_check_result else None
            
            return {
                'user': user,
                'last_check_date': last_check_date
            }
            
        except Exception as e:
            logger.error(f"Failed to get dashboard data: {e}")
            return {}
    
    async def get_admin_statistics(self) -> Dict[str, Any]:
        """Get admin statistics."""
        try:
            # Total users
            users_query = "SELECT COUNT(*) as total FROM users"
            users_result = execute_query(users_query, (), fetch="one")
            total_users = users_result['total'] if users_result else 0
            
            # Active users (users with checks in last 30 days)
            active_users_query = """
                SELECT COUNT(DISTINCT user_id) as active 
                FROM checks 
                WHERE created_at >= datetime('now', '-30 days')
            """
            active_users_result = execute_query(active_users_query, (), fetch="one")
            active_users = active_users_result['active'] if active_users_result else 0
            
            # Total checks
            checks_query = "SELECT COUNT(*) as total FROM checks"
            checks_result = execute_query(checks_query, (), fetch="one")
            total_checks = checks_result['total'] if checks_result else 0
            
            # Authentic checks
            auth_checks_query = "SELECT COUNT(*) as authentic FROM checks WHERE authenticity = 1"
            auth_checks_result = execute_query(auth_checks_query, (), fetch="one")
            authentic_checks = auth_checks_result['authentic'] if auth_checks_result else 0
            
            # Fake checks
            fake_checks = total_checks - authentic_checks
            
            # Total companies
            companies_query = "SELECT COUNT(*) as total FROM companies"
            companies_result = execute_query(companies_query, (), fetch="one")
            total_companies = companies_result['total'] if companies_result else 0
            
            # Last activity
            last_activity_query = """
                SELECT created_at FROM checks 
                ORDER BY created_at DESC 
                LIMIT 1
            """
            last_activity_result = execute_query(last_activity_query, (), fetch="one")
            last_activity = last_activity_result['created_at'] if last_activity_result else None
            
            return {
                'total_users': total_users,
                'active_users': active_users,
                'total_checks': total_checks,
                'authentic_checks': authentic_checks,
                'fake_checks': fake_checks,
                'total_companies': total_companies,
                'last_activity': last_activity,
                'system_status': 'OK'
            }
            
        except Exception as e:
            logger.error(f"Failed to get admin statistics: {e}")
            return {}
