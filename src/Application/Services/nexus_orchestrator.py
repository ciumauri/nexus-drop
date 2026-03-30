from typing import Dict, List, Any
from src.Infrastructure.Integrations.exchange_service import ExchangeRateService
from src.Infrastructure.AI.ad_generator import AdGeneratorService
from src.Infrastructure.AI.visual_factory import VisualFactory
from src.Domain.Product.entities import GlobalProduct
from src.Domain.Marketing.frameworks import ImpulseFramework, EmotionalSins

class NexusOrchestrator:
    """Orquestrador principal do Nexus Drop"""
    
    def __init__(self, gemini_api_key: str, groq_api_key: str = None):
        self.exchange_service = ExchangeRateService()
        self.ad_generator = AdGeneratorService(
            gemini_api_key=gemini_api_key,
            groq_api_key=groq_api_key
        )
        self.visual_factory = VisualFactory()
    
    def generate_campaign(self, product_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Gera campanha completa para um produto
        product_data: {
            "name": str,
            "cost_usd": float,
            "aliexpress_url": str
        }
        """
        # 1. Criar produto global
        product = GlobalProduct(
            id="temp_id",
            name=product_data["name"],
            cost_usd=product_data["cost_usd"]
        )
        
        # 2. Calcular preços
        usd_rate = 1.0
        brl_rate = self.exchange_service.get_rate("USD", "BRL")
        eur_rate = self.exchange_service.get_rate("USD", "EUR")
        
        prices = {
            "USD": product.calculate_price(usd_rate, 0.08, 0.15, 0.40),  # Amazon EUA
            "BRL": product.calculate_price(brl_rate, 0.12, 0.20, 0.40),  # Mercado Livre
            "EUR": product.calculate_price(eur_rate, 0.10, 0.16, 0.40)   # Amazon EU
        }
        
        # 3. Ordenar pecados por aderência ao produto (eficiência de foco na IA)
        url = product_data.get("aliexpress_url", "") or ""
        primary_sins = self.ad_generator.infer_primary_sins(product.name, url)

        # 4. Gerar copies: 7 gatilhos × 4 passos principais = até 28 variações
        copies = {}
        for sin in primary_sins:
            for step in [1, 3, 6, 10]:
                copy = self.ad_generator.generate_copy(
                    product.name,
                    step,
                    sin,
                    "LATAM",
                    aliexpress_url=url,
                    primary_sins=primary_sins,
                )
                copies[f"{sin}_{step}"] = copy

        # 5. Prompts de imagem por gatilho (mesma ordem de prioridade)
        image_prompts = {}
        for sin in primary_sins:
            image_prompts[sin] = self.visual_factory.generate_prompt(product.name, sin)

        return {
            "product": {
                "name": product.name,
                "cost_usd": product.cost_usd,
                "prices": prices
            },
            "copies": copies,
            "image_prompts": image_prompts,
            "strategy": {
                "framework": "ImpulseFramework",
                "target_mobile": True,
                "emotional_triggers": list(EmotionalSins.GATILHOS.keys()),
                "primary_sins_ordered": primary_sins,
            }
        }
