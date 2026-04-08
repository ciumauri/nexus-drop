from sqlalchemy.orm import Session
from sqlalchemy import and_, case, desc, func, nullslast, or_
from typing import List, Optional, Dict, Any, Tuple
from .models import Product, Campaign, Publication, ExchangeRate, UserMinedProductShortlist
from datetime import datetime, timedelta, timezone

class ProductRepository:
    def __init__(self, db: Session):
        self.db = db
    
    def create(self, product_data: Dict[str, Any]) -> Product:
        product = Product(**product_data)
        self.db.add(product)
        self.db.commit()
        self.db.refresh(product)
        return product
    
    def get_by_id(self, product_id: int) -> Optional[Product]:
        return self.db.query(Product).filter(Product.id == product_id).first()
    
    def get_by_name(self, name: str) -> Optional[Product]:
        return self.db.query(Product).filter(Product.name == name).first()
    
    def list_all(
        self,
        *,
        user_id: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
        mined_only: bool = False,
        manual_only: bool = False,
        shortlist_only: bool = False,
    ) -> List[Product]:
        q = self.db.query(Product)
        # Prioridade na vitrine minerada: oportunidades marcadas como tendência primeiro
        _trend_order = case((Product.is_trending.is_(True), 1), else_=0)

        if shortlist_only:
            if not user_id:
                return []
            ums = UserMinedProductShortlist
            coalesce_pin = func.coalesce(Product.seller_shortlist_at, ums.created_at)
            q = (
                self.db.query(Product)
                .outerjoin(
                    ums,
                    and_(ums.product_id == Product.id, ums.user_id == user_id),
                )
                .filter(
                    or_(
                        and_(Product.user_id == user_id, Product.seller_shortlist_at.isnot(None)),
                        and_(
                            Product.user_id.is_(None),
                            Product.source.isnot(None),
                            ums.user_id.isnot(None),
                        ),
                    )
                )
                .order_by(nullslast(desc(coalesce_pin)))
            )
            return q.offset(skip).limit(limit).all()
        elif mined_only:
            # Catálogo minerado partilhado (sem dono de tenant)
            q = q.filter(Product.user_id.is_(None), Product.source.isnot(None))
            q = q.order_by(
                desc(_trend_order),
                nullslast(desc(Product.mined_at)),
                desc(Product.created_at),
            )
        elif manual_only:
            if not user_id:
                return []
            q = q.filter(Product.user_id == user_id, Product.source.is_(None))
            q = q.order_by(Product.created_at.desc())
        else:
            if user_id:
                q = q.filter(
                    or_(
                        Product.user_id == user_id,
                        and_(Product.user_id.is_(None), Product.source.isnot(None)),
                    )
                )
            else:
                q = q.filter(
                    Product.user_id.is_(None),
                    Product.source.isnot(None),
                )
            q = q.order_by(desc(_trend_order), Product.created_at.desc())
        return q.offset(skip).limit(limit).all()
    
    def update(self, product_id: int, update_data: Dict[str, Any]) -> Optional[Product]:
        product = self.get_by_id(product_id)
        if product:
            for key, value in update_data.items():
                setattr(product, key, value)
            self.db.commit()
            self.db.refresh(product)
        return product
    
    def delete(self, product_id: int) -> bool:
        product = self.get_by_id(product_id)
        if product:
            self.db.delete(product)
            self.db.commit()
            return True
        return False

    def get_mined_shortlist_timestamps_for_user(
        self, user_id: str, product_ids: List[int]
    ) -> Dict[int, datetime]:
        if not product_ids:
            return {}
        rows = (
            self.db.query(UserMinedProductShortlist)
            .filter(
                UserMinedProductShortlist.user_id == user_id,
                UserMinedProductShortlist.product_id.in_(product_ids),
            )
            .all()
        )
        return {r.product_id: r.created_at for r in rows}

    def set_mined_product_shortlist(
        self, user_id: str, product_id: int, *, in_shortlist: bool
    ) -> Optional[datetime]:
        row = (
            self.db.query(UserMinedProductShortlist)
            .filter_by(user_id=user_id, product_id=product_id)
            .first()
        )
        if in_shortlist:
            if row:
                return row.created_at
            ts = datetime.now(timezone.utc)
            ent = UserMinedProductShortlist(
                user_id=user_id, product_id=product_id, created_at=ts
            )
            self.db.add(ent)
            self.db.commit()
            self.db.refresh(ent)
            return ent.created_at
        if row:
            self.db.delete(row)
            self.db.commit()
        return None

class CampaignRepository:
    def __init__(self, db: Session):
        self.db = db
    
    def create(self, campaign_data: Dict[str, Any]) -> Campaign:
        campaign = Campaign(**campaign_data)
        self.db.add(campaign)
        self.db.commit()
        self.db.refresh(campaign)
        return campaign
    
    def get_by_id(self, campaign_id: int) -> Optional[Campaign]:
        return self.db.query(Campaign).filter(Campaign.id == campaign_id).first()

    def get_by_id_with_product(
        self, *, campaign_id: int, user_id: Optional[str] = None
    ) -> Optional[Tuple[Campaign, Product]]:
        q = (
            self.db.query(Campaign, Product)
            .join(Product, Product.id == Campaign.product_id)
            .filter(Campaign.id == campaign_id)
        )
        if user_id:
            q = q.filter(Campaign.user_id == user_id)
        row = q.first()
        return row
    
    def get_by_product_id(self, product_id: int) -> List[Campaign]:
        return self.db.query(Campaign).filter(Campaign.product_id == product_id).all()
    
    def update_status(self, campaign_id: int, status: str) -> Optional[Campaign]:
        campaign = self.get_by_id(campaign_id)
        if campaign:
            campaign.status = status
            self.db.commit()
            self.db.refresh(campaign)
        return campaign

    def merge_strategy_config(
        self,
        *,
        campaign_id: int,
        user_id: Optional[str],
        patch: Dict[str, Any],
    ) -> Optional[Tuple[Campaign, Product]]:
        """IMG-3 — actualiza chaves em strategy_config (None remove a chave)."""
        row = self.get_by_id_with_product(campaign_id=campaign_id, user_id=user_id)
        if not row:
            return None
        campaign, product = row
        sc = campaign.strategy_config if isinstance(campaign.strategy_config, dict) else {}
        new_sc = dict(sc)
        for k, v in patch.items():
            if v is None:
                new_sc.pop(k, None)
            else:
                new_sc[k] = v
        campaign.strategy_config = new_sc
        self.db.commit()
        self.db.refresh(campaign)
        return (campaign, product)

    def merge_generated_images(
        self,
        *,
        campaign_id: int,
        user_id: Optional[str],
        new_images: Dict[str, Any],
    ) -> Optional[Campaign]:
        """Acrescenta / substitui entradas em campaign.generated_images (JSON)."""
        row = self.get_by_id_with_product(campaign_id=campaign_id, user_id=user_id)
        if not row:
            return None
        campaign, _ = row
        base = campaign.generated_images if isinstance(campaign.generated_images, dict) else {}
        merged = {**base, **new_images}
        campaign.generated_images = merged
        self.db.commit()
        self.db.refresh(campaign)
        return campaign

    def list_ready_for_publishing(self) -> List[Campaign]:
        return self.db.query(Campaign).filter(
            Campaign.status == "ready"
        ).all()

    def list_latest_with_product(
        self, *, user_id: Optional[str] = None, skip: int = 0, limit: int = 50
    ) -> List[Tuple[Campaign, Product]]:
        q = self.db.query(Campaign, Product).join(Product, Product.id == Campaign.product_id)
        if user_id:
            q = q.filter(Campaign.user_id == user_id)
        return q.order_by(Campaign.created_at.desc()).offset(skip).limit(limit).all()

class PublicationRepository:
    def __init__(self, db: Session):
        self.db = db
    
    def create(self, publication_data: Dict[str, Any]) -> Publication:
        publication = Publication(**publication_data)
        self.db.add(publication)
        self.db.commit()
        self.db.refresh(publication)
        return publication
    
    def get_by_campaign_id(
        self, *, campaign_id: int, user_id: Optional[str] = None
    ) -> List[Publication]:
        q = self.db.query(Publication).filter(Publication.campaign_id == campaign_id)
        if user_id:
            q = q.filter(Publication.user_id == user_id)
        return q.order_by(Publication.created_at.desc()).all()

    def list_all(
        self, *, user_id: Optional[str] = None, skip: int = 0, limit: int = 100
    ) -> List[Publication]:
        q = self.db.query(Publication)
        if user_id:
            q = q.filter(Publication.user_id == user_id)
        return q.order_by(Publication.created_at.desc()).offset(skip).limit(limit).all()
    
    def update_metrics(self, publication_id: int, metrics: Dict[str, Any]) -> Optional[Publication]:
        publication = self.db.query(Publication).filter(
            Publication.id == publication_id
        ).first()
        
        if publication:
            for key, value in metrics.items():
                if hasattr(publication, key):
                    setattr(publication, key, value)
            self.db.commit()
            self.db.refresh(publication)
        return publication
    
    def get_successful_publications(self, days: int = 30) -> List[Publication]:
        cutoff_date = datetime.now() - timedelta(days=days)
        return self.db.query(Publication).filter(
            Publication.success == True,
            Publication.published_at >= cutoff_date
        ).all()

class ExchangeRateRepository:
    def __init__(self, db: Session):
        self.db = db
    
    def create_or_update(self, base: str, target: str, rate: float) -> ExchangeRate:
        # Check if existing rate exists
        existing = self.db.query(ExchangeRate).filter(
            ExchangeRate.base_currency == base,
            ExchangeRate.target_currency == target,
            ExchangeRate.valid_until > datetime.now()
        ).first()
        
        if existing:
            existing.rate = rate
            existing.valid_until = datetime.now() + timedelta(hours=1)
            self.db.commit()
            self.db.refresh(existing)
            return existing
        
        # Create new rate
        exchange_rate = ExchangeRate(
            base_currency=base,
            target_currency=target,
            rate=rate,
            valid_until=datetime.now() + timedelta(hours=1)
        )
        self.db.add(exchange_rate)
        self.db.commit()
        self.db.refresh(exchange_rate)
        return exchange_rate
    
    def get_latest_rate(self, base: str, target: str) -> Optional[float]:
        rate = self.db.query(ExchangeRate).filter(
            ExchangeRate.base_currency == base,
            ExchangeRate.target_currency == target,
            ExchangeRate.valid_until > datetime.now()
        ).first()
        
        return rate.rate if rate else None
    
    def get_all_latest(self) -> Dict[str, float]:
        rates = self.db.query(ExchangeRate).filter(
            ExchangeRate.valid_until > datetime.now()
        ).all()
        
        return {
            f"{rate.base_currency}_{rate.target_currency}": rate.rate
            for rate in rates
        }
