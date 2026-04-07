from typing import Dict, Any, List, Optional
from dataclasses import dataclass
import time

from ..Services.marketplace_spy.adapters.shopee_br import shopee_br_product_url
from ...Infrastructure.Marketplaces.meli_adapter import MercadoLivreAdapter, MeliProduct
from ...Infrastructure.Marketplaces.amazon_adapter import AmazonAdapter, AmazonProduct
from ...Infrastructure.Marketplaces.shopee_adapter import ShopeeAdapter, ShopeeProduct

@dataclass
class CampaignData:
    product_name: str
    product_description: str
    prices: Dict[str, float]  # USD, BRL, EUR
    images: List[str]
    copies: Dict[str, Dict[str, str]]  # Copies por gatilho/passo
    target_markets: List[str]  # ["MELI", "AMAZON_USA", "SHOPEE"]

@dataclass
class PublishResult:
    marketplace: str
    success: bool
    product_id: str
    url: str
    error: str = None

class PublishCampaignUseCase:
    """Caso de uso para publicar campanha em múltiplos marketplaces"""
    
    def __init__(self, 
                 meli_adapter: MercadoLivreAdapter = None,
                 amazon_adapter: AmazonAdapter = None,
                 shopee_adapter: ShopeeAdapter = None):
        
        self.meli_adapter = meli_adapter
        self.amazon_adapter = amazon_adapter
        self.shopee_adapter = shopee_adapter

    def _meli_adapter_for(self, user_id: Optional[str]):
        from src.nexus_runtime import build_meli_adapter_for_user

        return build_meli_adapter_for_user(user_id)

    def _amazon_adapter_for(self, user_id: Optional[str]):
        from src.nexus_runtime import build_amazon_adapter_for_user

        return build_amazon_adapter_for_user(user_id)

    def _shopee_for_publish(self, user_id: Optional[str]):
        from src.nexus_runtime import resolve_shopee_for_publish

        return resolve_shopee_for_publish(user_id)
    
    def execute(self, campaign: CampaignData, user_id: Optional[str] = None) -> List[PublishResult]:
        """Publica campanha nos marketplaces configurados.

        Com `user_id`, credenciais em Supabase `integrations` fazem overlay sobre env
        (Meli, Amazon SP-API, Shopee partner + access_token).
        """
        results = []
        meli = self._meli_adapter_for(user_id)
        
        # Publicar no Mercado Livre Brasil
        if "MELI" in campaign.target_markets and meli:
            try:
                meli_result = self._publish_to_meli(campaign, meli)
                results.append(meli_result)
            except Exception as e:
                results.append(PublishResult(
                    marketplace="MELI",
                    success=False,
                    product_id="",
                    url="",
                    error=str(e)
                ))
        
        amazon = self._amazon_adapter_for(user_id)
        if "AMAZON_USA" in campaign.target_markets and amazon:
            try:
                amazon_result = self._publish_to_amazon_usa(campaign, amazon)
                results.append(amazon_result)
            except Exception as e:
                results.append(PublishResult(
                    marketplace="AMAZON_USA",
                    success=False,
                    product_id="",
                    url="",
                    error=str(e)
                ))

        shopee_ad, shopee_tok = self._shopee_for_publish(user_id)
        if "SHOPEE" in campaign.target_markets and shopee_ad:
            if not (shopee_tok or "").strip():
                results.append(
                    PublishResult(
                        marketplace="SHOPEE",
                        success=False,
                        product_id="",
                        url="",
                        error="Shopee access_token em falta (integrations ou SHOPEE_ACCESS_TOKEN).",
                    )
                )
            else:
                try:
                    shopee_result = self._publish_to_shopee(
                        campaign, shopee_ad, shopee_tok.strip()
                    )
                    results.append(shopee_result)
                except Exception as e:
                    results.append(PublishResult(
                        marketplace="SHOPEE",
                        success=False,
                        product_id="",
                        url="",
                        error=str(e)
                    ))
        
        return results
    
    def _publish_to_meli(
        self, campaign: CampaignData, meli_adapter: MercadoLivreAdapter
    ) -> PublishResult:
        """Publica no Mercado Livre Brasil"""
        
        # Selecionar melhor copy (prioridade: INVEJA + PASSO_6)
        best_copy = self._select_best_copy(campaign.copies, "INVEJA", 6)
        
        meli_product = MeliProduct(
            title=best_copy["headline_mobile"] + " - " + campaign.product_name,
            price=campaign.prices["BRL"],
            currency_id="BRL",
            available_quantity=50,
            buying_mode="buy_it_now",
            listing_type_id="gold_special",
            condition="new",
            description=f"{best_copy['body_text']}\n\n{campaign.product_description}",
            pictures=[{"source": img} for img in campaign.images[:5]]
        )
        
        result = meli_adapter.publish_product(meli_product)
        
        return PublishResult(
            marketplace="MELI",
            success=True,
            product_id=result.get("id", ""),
            url=f"https://produto.mercadolivre.com.br/{result.get('id', '')}",
            error=None
        )
    
    def _publish_to_amazon_usa(
        self, campaign: CampaignData, amazon_adapter: AmazonAdapter
    ) -> PublishResult:
        """Publica na Amazon USA"""
        
        best_copy = self._select_best_copy(campaign.copies, "SOBERBA", 6)
        
        amazon_product = AmazonProduct(
            sku=f"NEXUS-{int(time.time())}",
            product_id="",  # UPC ou EAN
            product_id_type="UPC",
            condition_type="New",
            price=str(campaign.prices["USD"]),
            quantity=100,
            description=f"{best_copy['body_text']}\n\n{campaign.product_description}",
            title=best_copy["headline_mobile"] + " - " + campaign.product_name,
            bullet_points=[
                "Premium Quality Materials",
                "Exclusive Nexus Drop Design",
                "Fast Shipping Worldwide",
                "30-Day Money Back Guarantee"
            ],
            standard_product_id={"Type": "UPC", "Value": ""},
            main_image_url=campaign.images[0] if campaign.images else ""
        )
        
        # Amazon usa feed system, então retorna resultado do feed
        feed_result = amazon_adapter.submit_feed([amazon_product])
        
        return PublishResult(
            marketplace="AMAZON_USA",
            success=True,
            product_id=amazon_product.sku,
            url=f"https://amazon.com/dp/{amazon_product.sku}",
            error=None
        )
    
    def _publish_to_shopee(
        self,
        campaign: CampaignData,
        shopee_adapter: ShopeeAdapter,
        access_token: str,
    ) -> PublishResult:
        """Publica na Shopee Brasil"""
        
        best_copy = self._select_best_copy(campaign.copies, "LUXURIA", 3)
        
        shopee_product = ShopeeProduct(
            item_name=best_copy["headline_mobile"] + " - " + campaign.product_name,
            description=f"{best_copy['body_text']}\n\n{campaign.product_description}",
            original_price=campaign.prices["BRL"] * 1.2,  # Preço original inflado
            current_price=campaign.prices["BRL"],
            stock=100,
            item_status="NORMAL",
            category_id=100030,  # Categoria padrão (ajustar dinamicamente)
            images=campaign.images[:9],
            logistics={
                "logistic": [
                    {
                        "logistic_id": 1,  # Shopee Express
                        "fee": 0,
                        "size_id": 1
                    }
                ]
            }
        )
        
        result = shopee_adapter.add_item(shopee_product, access_token)
        
        return PublishResult(
            marketplace="SHOPEE",
            success=True,
            product_id=result.get("item", {}).get("item_id", ""),
            url=shopee_br_product_url(
                result.get("shop_id", "") or "",
                (result.get("item") or {}).get("item_id", "") or result.get("item_id", "") or "",
                title=shopee_product.item_name,
            ),
            error=None
        )
    
    def _select_best_copy(self, copies: Dict[str, Dict[str, str]], sin: str, step: int) -> Dict[str, str]:
        """Seleciona a melhor copy baseada no gatilho e passo"""
        key = f"{sin}_{step}"
        
        if key in copies:
            return copies[key]
        
        # Fallback: primeira copy disponível
        for copy_key, copy_value in copies.items():
            if sin in copy_key:
                return copy_value
        
        # Fallback final: primeira copy
        return list(copies.values())[0] if copies else {
            "headline_mobile": "Premium Product",
            "body_text": "High quality product",
            "cta_text": "Buy Now"
        }
