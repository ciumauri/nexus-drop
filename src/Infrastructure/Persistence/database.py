import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

def _normalize_database_url(url: str) -> str:
    """Supabase: acrescenta sslmode=require se faltar (pooler 6543 ou direct 5432). Sem pgbouncer=true."""
    if not url:
        return url
    if "supabase.co" in url and "sslmode=" not in url:
        return f"{url}{'&' if '?' in url else '?'}sslmode=require"
    return url


_raw_db_url = (os.getenv("DATABASE_URL") or "").strip()
if not _raw_db_url:
    raise RuntimeError(
        "DATABASE_URL não está definida. Use a connection string do Postgres do "
        "Supabase no .env (ver .env.example)."
    )

DATABASE_URL = _normalize_database_url(_raw_db_url)

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    """Dependency to get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    """Initialize database tables"""
    from .models import (
        ApiKey,
        Campaign,
        ExchangeRate,
        Opportunity,
        Product,
        Publication,
        UserMinedProductShortlist,
    )

    Base.metadata.create_all(bind=engine)
