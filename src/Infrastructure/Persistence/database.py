from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base
import os

def _normalize_database_url(url: str) -> str:
    """SSL obrigatório no Supabase; pooler modo transação (6543) precisa de pgbouncer=true."""
    if not url:
        return url
    out = url
    # https://supabase.com/docs/guides/database/connecting-to-postgres#connection-pooler
    if (
        "pooler.supabase.com" in out
        and ":6543" in out
        and "pgbouncer=" not in out.lower()
    ):
        out = f"{out}{'&' if '?' in out else '?'}pgbouncer=true"
    if "supabase.co" in out and "sslmode=" not in out:
        out = f"{out}{'&' if '?' in out else '?'}sslmode=require"
    return out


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
    from .models import Product, Campaign, Publication, ExchangeRate, ApiKey
    Base.metadata.create_all(bind=engine)
