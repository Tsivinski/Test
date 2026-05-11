# models.py - SQLAlchemy ORM models
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker


Base = declarative_base()


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True)
    name = Column(String, unique=True, nullable=False)
    password_hash = Column(String, nullable=False)
    csv_file_path = Column(String)
    pdf_folder_path = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    users = relationship("User", back_populates="company")
    checks = relationship("Check", back_populates="company")


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    telegram_id = Column(Integer, unique=True, nullable=False)
    first_name = Column(String)
    last_name = Column(String)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    company = relationship("Company", back_populates="users")
    checks = relationship("Check", back_populates="user")


class Check(Base):
    __tablename__ = "checks"

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    filename = Column(String)
    file_path = Column(String)
    issuer_bank = Column(String)
    status_operation = Column(String)
    date_str = Column(String)
    time_str = Column(String)
    operation_dt = Column(DateTime)
    authenticity = Column(String)
    probability = Column(Float)
    verdicts = Column(Text)
    metadata_json = Column(Text)
    features_json = Column(Text)
    label = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Relationships
    company = relationship("Company", back_populates="checks")
    user = relationship("User", back_populates="checks")




class ModelVersion(Base):
    __tablename__ = "model_versions"

    id = Column(Integer, primary_key=True)
    version = Column(String, nullable=False)
    feature_keys_hash = Column(String, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=False)


# Database setup
from src.config import get_database_url, DB_TYPE
try:
    engine = create_engine(get_database_url(), echo=False)
except Exception as e:
    # Fallback to SQLite if PostgreSQL is not available
    if DB_TYPE == "postgresql":
        import warnings
        warnings.warn(f"PostgreSQL not available, falling back to SQLite: {e}")
        from src.config import DATABASE_DIR
        sqlite_path = DATABASE_DIR / "checks.db"
        engine = create_engine(f"sqlite:///{sqlite_path}", echo=False)
    else:
        raise
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Create all tables"""
    Base.metadata.create_all(bind=engine)
