"""Database connection and session management."""
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from fastapi import HTTPException, status
from config import settings
import logging

logger = logging.getLogger(__name__)

# Track whether the database is available
db_available = False

# Database URL from settings
DATABASE_URL = settings.database_url

# Create engine with connection pooling
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=3600,
    echo=False
)

# Session factory
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()


def get_db():
    """Dependency for getting database sessions.
    
    Raises HTTP 503 if the database is not available,
    preventing raw SQLAlchemy errors from reaching clients.
    """
    if not db_available:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is not available. Auth features are disabled."
        )
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Initialize database tables."""
    global db_available
    from models import User, ChatSession, Message, KnowledgeNode, KnowledgeEdge
    try:
        Base.metadata.create_all(bind=engine)
        db_available = True
        logger.info("Database tables created successfully")
    except Exception as e:
        db_available = False
        logger.error(f"Error creating database tables: {e}")
        raise

