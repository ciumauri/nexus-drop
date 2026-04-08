from sqlalchemy import Column, Integer, String, Float, DateTime, Text, Boolean, JSON, ForeignKey
from sqlalchemy.sql import func

from .database import Base

class Product(Base):
    __tablename__ = "products"
    
    id = Column(Integer, primary_key=True, index=True)
    # Dono (Supabase auth.user.id). Nullable para produtos antigos.
    user_id = Column(String(64), nullable=True, index=True)
    name = Column(String(255), nullable=False)
    # Custo fornecedor (ex. AliExpress em USD). Opcional até haver ligação AM-2 / SKU.
    cost_usd = Column(Float, nullable=True)
    # Preço observado na listagem BR (radar / marketplace). Independente de cost_usd.
    listing_price_brl = Column(Float, nullable=True)
    aliexpress_url = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Preços calculados
    prices = Column(JSON)  # {"USD": x, "BRL": y, "EUR": z}
    
    # Metadata
    category = Column(String(100))
    tags = Column(JSON)  # Lista de tags
    status = Column(String(20), default="active")  # active, inactive, archived
    # Auto-mining / proveniência (AM-1)
    source = Column(String(64), nullable=True)
    external_url = Column(Text, nullable=True)
    mined_at = Column(DateTime(timezone=True), nullable=True)
    # AM-3 / vitrine: candidato de lista tendência / mais vendidos (nullable = manual ou legado)
    is_trending = Column(Boolean, nullable=True)
    # AM-4: pecado / justificativa do CognitiveArbitrageSelector (antes do dashboard / campanha)
    cognitive_selection = Column(JSON, nullable=True)
    # Favoritos do vendedor: campanhas em lote a partir de “Meus produtos”
    seller_shortlist_at = Column(DateTime(timezone=True), nullable=True)


class UserMinedProductShortlist(Base):
    """Favorito por tenant em produto da vitrine pública minerada (`products.user_id` NULL)."""

    __tablename__ = "user_mined_product_shortlist"

    user_id = Column(String(64), primary_key=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="CASCADE"), primary_key=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Campaign(Base):
    __tablename__ = "campaigns"
    
    id = Column(Integer, primary_key=True, index=True)
    # Dono (Supabase auth.user.id). Nullable para campanhas antigas.
    user_id = Column(String(64), nullable=True, index=True)
    product_id = Column(Integer, nullable=False)
    name = Column(String(255), nullable=False)
    
    # Conteúdo gerado
    copies = Column(JSON)  # Copies por gatilho/passo
    image_prompts = Column(JSON)  # Prompts de imagem
    # IMG-1: URLs DALL·E (temporárias); IMG-2 = Supabase Storage
    generated_images = Column(JSON, nullable=True)

    # Configuração
    target_markets = Column(JSON)  # ["MELI", "AMAZON_USA", "SHOPEE"]
    strategy_config = Column(JSON)  # Configurações específicas
    # Decisão do agente de arbitragem cognitiva (aprendizado / auditoria)
    cognitive_selection = Column(JSON, nullable=True)

    # Status
    status = Column(String(20), default="draft")  # draft, generating, ready, published
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

class Publication(Base):
    __tablename__ = "publications"
    
    id = Column(Integer, primary_key=True, index=True)
    # Dono (Supabase auth.user.id). Nullable para publicações antigas.
    user_id = Column(String(64), nullable=True, index=True)
    campaign_id = Column(Integer, nullable=False)
    marketplace = Column(String(50), nullable=False)  # MELI, AMAZON, SHOPEE
    
    # Resultados da publicação
    product_id = Column(String(255))  # ID no marketplace
    url = Column(Text)
    success = Column(Boolean, default=False)
    error_message = Column(Text)
    # SH-3: cópia dos preços enviados na publicação (USD/BRL/…), para margem vs custo sem API live
    listing_prices = Column(JSON, nullable=True)
    
    # Métricas
    views = Column(Integer, default=0)
    clicks = Column(Integer, default=0)
    conversions = Column(Integer, default=0)
    revenue = Column(Float, default=0.0)
    
    # Timestamps
    published_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class Opportunity(Base):
    """AM-5 — fila de oportunidades (mining → aceitar / gerar campanha)."""

    __tablename__ = "opportunities"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(64), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.id", ondelete="SET NULL"), nullable=True)
    source = Column(String(64), nullable=False)
    external_url = Column(Text, nullable=True)
    name = Column(String(255), nullable=False)
    cost_usd = Column(Float, nullable=True)
    status = Column(String(20), nullable=False, default="open")
    cognitive_selection = Column(JSON, nullable=True)
    mined_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class ExchangeRate(Base):
    __tablename__ = "exchange_rates"
    
    id = Column(Integer, primary_key=True, index=True)
    base_currency = Column(String(3), nullable=False)  # USD
    target_currency = Column(String(3), nullable=False)  # BRL, EUR
    rate = Column(Float, nullable=False)
    
    # Timestamps
    valid_from = Column(DateTime(timezone=True), server_default=func.now())
    valid_until = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class ApiKey(Base):
    __tablename__ = "api_keys"
    
    id = Column(Integer, primary_key=True, index=True)
    service = Column(String(50), nullable=False)  # GEMINI, MELI, AMAZON, SHOPEE
    key_name = Column(String(100), nullable=False)
    encrypted_key = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True)
    
    # Metadata
    last_used = Column(DateTime(timezone=True))
    usage_count = Column(Integer, default=0)
    
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class SystemRuntimeSetting(Base):
    """Chave/valor editável por admin da plataforma (fallback: env)."""

    __tablename__ = "system_runtime_settings"

    key = Column(String(128), primary_key=True, index=True)
    value = Column(Text, nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
