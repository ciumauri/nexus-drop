from typing import Any, Dict, List, Optional

from src.Application.Services.selector import (
    CognitiveArbitrageSelector,
    cognitive_selection_record,
    merge_sin_order,
)
from src.Domain.Marketing.frameworks import EmotionalSins
from src.Domain.Product.entities import GlobalProduct
from src.Infrastructure.AI.ad_generator import AdGeneratorService
from src.Infrastructure.AI.visual_factory import VisualFactory
from src.Infrastructure.Integrations.exchange_service import ExchangeRateService


class NexusOrchestrator:
    """Orquestrador: seleção cognitiva → preços → cópias → imagens → persistência."""

    def __init__(self, gemini_api_key: str, groq_api_key: str = None):
        self.exchange_service = ExchangeRateService()
        self.ad_generator = AdGeneratorService(
            gemini_api_key=gemini_api_key,
            groq_api_key=groq_api_key,
        )
        self.selector = CognitiveArbitrageSelector(gemini_api_key=gemini_api_key)
        self.visual_factory = VisualFactory()

    def generate_campaign(self, product_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        product_data: name, cost_usd, aliexpress_url, opcional:
          - aliexpress_description: texto original da página
          - target_markets: lista de marketplaces
          - persist: bool (default True) grava Product + Campaign com cognitive_selection
          - existing_product_id: int — reutiliza produto persistido (mesmo user_id); evita duplicar linha em products
        """
        persist = product_data.get("persist", True)
        user_id = product_data.get("user_id") or None
        raw_existing = product_data.get("existing_product_id")
        existing_product_id: Optional[int] = (
            int(raw_existing) if raw_existing is not None else None
        )

        description = (product_data.get("aliexpress_description") or "") or ""

        listing_brl_anchor: Optional[float] = None
        use_listing_brl_for_prices = False

        if existing_product_id is not None:
            from src.Infrastructure.Persistence.database import SessionLocal
            from src.Infrastructure.Persistence.repositories import ProductRepository

            _db = SessionLocal()
            try:
                _pr = ProductRepository(_db)
                prod_row = _pr.get_by_id(existing_product_id)
                if prod_row is None:
                    raise ValueError(f"Produto {existing_product_id} não encontrado.")
                if user_id and prod_row.user_id and prod_row.user_id != user_id:
                    raise ValueError("Produto não pertence ao utilizador.")
                cost_raw = prod_row.cost_usd
                cost_f = float(cost_raw) if cost_raw is not None else 0.0
                use_listing_brl_for_prices = cost_f <= 0
                lb_attr = getattr(prod_row, "listing_price_brl", None)
                if lb_attr is not None:
                    try:
                        listing_brl_anchor = float(lb_attr)
                    except (TypeError, ValueError):
                        listing_brl_anchor = None
                if (
                    (listing_brl_anchor is None or listing_brl_anchor <= 0)
                    and isinstance(prod_row.prices, dict)
                ):
                    br_json = prod_row.prices.get("BRL")
                    if br_json is not None:
                        try:
                            listing_brl_anchor = float(br_json)
                        except (TypeError, ValueError):
                            listing_brl_anchor = None
                if listing_brl_anchor is not None and listing_brl_anchor <= 0:
                    listing_brl_anchor = None

                product = GlobalProduct(
                    id=str(prod_row.id),
                    name=prod_row.name,
                    cost_usd=float(cost_raw or 0),
                )
                url = (prod_row.aliexpress_url or "") or ""
            finally:
                _db.close()
        else:
            product = GlobalProduct(
                id="temp_id",
                name=product_data["name"],
                cost_usd=float(product_data["cost_usd"]),
            )
            url = (product_data.get("aliexpress_url") or "") or ""

        usd_rate = 1.0
        brl_rate = self.exchange_service.get_rate("USD", "BRL")
        eur_rate = self.exchange_service.get_rate("USD", "EUR")

        prices = {
            "USD": product.calculate_price(usd_rate, 0.08, 0.15, 0.40),
            "BRL": product.calculate_price(brl_rate, 0.12, 0.20, 0.40),
            "EUR": product.calculate_price(eur_rate, 0.10, 0.16, 0.40),
        }
        if (
            existing_product_id is not None
            and use_listing_brl_for_prices
            and listing_brl_anchor is not None
            and listing_brl_anchor > 0
        ):
            prices["BRL"] = round(listing_brl_anchor, 2)
            if brl_rate > 0:
                prices["USD"] = round(listing_brl_anchor / brl_rate, 2)
            if eur_rate > 0 and brl_rate > 0:
                prices["EUR"] = round((listing_brl_anchor / brl_rate) * eur_rate, 2)

        selection, used_llm = self.selector.select(
            product_title=product.name,
            description=description,
            aliexpress_url=url,
        )
        heuristic_order = self.ad_generator.infer_primary_sins(
            f"{product.name} {description}".strip(), url
        )
        primary_sins = merge_sin_order(selection.pecado_primario, heuristic_order)

        copies: Dict[str, Any] = {}
        for sin in primary_sins:
            for step in [1, 3, 6, 10]:
                copy = self.ad_generator.generate_copy(
                    product.name,
                    step,
                    sin,
                    "LATAM",
                    aliexpress_url=url,
                    primary_sins=primary_sins,
                    temperatura_copy=selection.temperatura_copy,
                )
                copies[f"{sin}_{step}"] = copy

        image_prompts: Dict[str, str] = {}
        for sin in primary_sins:
            image_prompts[sin] = self.visual_factory.generate_prompt(product.name, sin)

        cognitive_payload = cognitive_selection_record(
            selection, used_llm, self.selector.model_name
        )

        strategy: Dict[str, Any] = {
            "framework": "ImpulseFramework",
            "target_mobile": True,
            "emotional_triggers": list(EmotionalSins.GATILHOS.keys()),
            "primary_sins_ordered": primary_sins,
            "cognitive_arbitrage": cognitive_payload,
        }

        campaign_id: Optional[int] = None
        product_id: Optional[int] = None
        if persist:
            try:
                from src.Infrastructure.Persistence.database import SessionLocal
                from src.Infrastructure.Persistence.repositories import (
                    CampaignRepository,
                    ProductRepository,
                )

                db = SessionLocal()
                try:
                    pr = ProductRepository(db)
                    cr = CampaignRepository(db)
                    if existing_product_id is not None:
                        prod_row = pr.get_by_id(existing_product_id)
                        if prod_row is None:
                            raise ValueError(f"Produto {existing_product_id} não encontrado.")
                        pr.update(
                            existing_product_id,
                            {"prices": prices, "cognitive_selection": cognitive_payload},
                        )
                        product_id = existing_product_id
                    else:
                        create_kw: Dict[str, Any] = {
                            "user_id": user_id,
                            "name": product.name[:255],
                            "cost_usd": product.cost_usd,
                            "aliexpress_url": url or None,
                            "prices": prices,
                            "status": "active",
                            "cognitive_selection": cognitive_payload,
                        }
                        if product_data.get("source"):
                            create_kw["source"] = str(product_data["source"])[:64]
                        if product_data.get("external_url"):
                            create_kw["external_url"] = str(product_data["external_url"]) or None
                        prod_row = pr.create(create_kw)
                        product_id = prod_row.id
                    camp = cr.create(
                        {
                            "user_id": user_id,
                            "product_id": prod_row.id,
                            "name": f"Campanha: {product.name}"[:255],
                            "copies": copies,
                            "image_prompts": image_prompts,
                            "target_markets": product_data.get(
                                "target_markets", ["MELI"]
                            ),
                            "strategy_config": strategy,
                            "cognitive_selection": cognitive_payload,
                            "status": "ready",
                        }
                    )
                    campaign_id = camp.id
                finally:
                    db.close()
            except Exception as e:
                print(f"Persistência de campanha ignorada: {e}")

        if campaign_id is not None:
            strategy["cognitive_arbitrage"]["campaign_id"] = campaign_id
        if product_id is not None:
            strategy["cognitive_arbitrage"]["product_id"] = product_id

        return {
            "product": {
                "name": product.name,
                "cost_usd": product.cost_usd,
                "prices": prices,
                "aliexpress_url": url or None,
            },
            "copies": copies,
            "image_prompts": image_prompts,
            "strategy": strategy,
        }
