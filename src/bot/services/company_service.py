"""
Company service for Telegram bot.
"""
from typing import Dict, Any, Optional, List
from datetime import datetime
import bcrypt

from src.monitoring.logging import get_logger
from src.db import create_company as db_create_company, get_company_by_name as db_get_company_by_name, get_company_by_id

logger = get_logger(__name__)


class CompanyService:
    """Service for company management."""
    
    async def get_company_by_name(self, name: str) -> Optional[Dict[str, Any]]:
        """Get company by name."""
        try:
            company = db_get_company_by_name(name)
            if company:
                return dict(company)
            return None
        except Exception as e:
            logger.error(f"Failed to get company by name: {e}")
            return None
    
    async def get_company_by_id(self, company_id: int) -> Optional[Dict[str, Any]]:
        """Get company by ID."""
        try:
            company = db_get_company_by_id(company_id)
            if company:
                return dict(company)
            return None
        except Exception as e:
            logger.error(f"Failed to get company by id: {e}")
            return None
    
    async def create_company(self, name: str, password: str, csv_file_path: str = None, pdf_folder_path: str = None) -> Optional[int]:
        """Create a new company."""
        try:
            # Check if company already exists
            existing = await self.get_company_by_name(name)
            if existing:
                logger.warning(f"Company {name} already exists")
                return None
            
            # Hash password
            password_hash = bcrypt.hashpw(
                password.encode("utf-8"), 
                bcrypt.gensalt()
            ).decode("utf-8")
            
            # Create company
            company_id = db_create_company(
                name=name,
                password_hash=password_hash,
                csv_file_path=csv_file_path,
                pdf_folder_path=pdf_folder_path
            )
            
            logger.info(f"Created company {name} with ID {company_id}")
            return company_id
            
        except Exception as e:
            logger.error(f"Failed to create company: {e}")
            return None
    
    async def verify_company_password(self, name: str, password: str) -> bool:
        """Verify company password."""
        try:
            company = await self.get_company_by_name(name)
            if not company:
                return False
            
            password_hash = company.get('password_hash')
            if not password_hash:
                return False
            
            return bcrypt.checkpw(
                password.encode("utf-8"),
                password_hash.encode("utf-8")
            )
        except Exception as e:
            logger.error(f"Failed to verify company password: {e}")
            return False

