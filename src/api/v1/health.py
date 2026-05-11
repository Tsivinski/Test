"""Health check endpoints."""
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from datetime import datetime
import psutil

from src.db.database import get_db
from src.models import User
from src.api.dependencies.auth import get_current_user
from src.api.dependencies.rbac import require_role

router = APIRouter(prefix="/health", tags=["health"])


@router.get("/live")
async def liveness_probe():
    """
    Kubernetes liveness probe.
    
    Returns 200 if application is running.
    """
    return {
        "status": "alive",
        "timestamp": datetime.utcnow().isoformat()
    }


@router.get("/ready")
async def readiness_probe(db: Session = Depends(get_db)):
    """
    Kubernetes readiness probe.
    
    Returns 200 if application is ready to serve requests.
    Checks database connectivity.
    """
    try:
        # Check database (SQLAlchemy 2: explicit text())
        db.execute(text("SELECT 1"))
        
        return {
            "status": "ready",
            "database": "connected",
            "timestamp": datetime.utcnow().isoformat()
        }
    except Exception as e:
        return {
            "status": "not_ready",
            "database": "disconnected",
            "error": str(e),
            "timestamp": datetime.utcnow().isoformat()
        }


@router.get("/detailed")
async def detailed_health_check(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin"))
):
    """
    Detailed health check with comprehensive system information.
    
    Admin only.
    """
    # Database check
    try:
        db.execute(text("SELECT 1"))
        db_healthy = True
        db_error = None
    except Exception as e:
        db_healthy = False
        db_error = str(e)
    
    # System resources
    try:
        cpu_percent = psutil.cpu_percent(interval=1)
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        
        system_healthy = (
            cpu_percent < 90 and
            memory.percent < 90 and
            disk.percent < 95
        )
        
        system_info = {
            "cpu_percent": cpu_percent,
            "memory_percent": memory.percent,
            "disk_percent": disk.percent,
            "status": "healthy" if system_healthy else "degraded"
        }
    except Exception as e:
        system_healthy = False
        system_info = {
            "status": "unavailable",
            "error": str(e)
        }
    
    # Overall health
    overall_healthy = db_healthy and system_healthy
    
    return {
        "status": "healthy" if overall_healthy else "unhealthy",
        "components": {
            "database": {
                "status": "healthy" if db_healthy else "unhealthy",
                "error": db_error
            },
            "system": system_info,
            "api": {
                "status": "healthy",
                "version": "1.0.0"
            }
        },
        "timestamp": datetime.utcnow().isoformat()
    }

