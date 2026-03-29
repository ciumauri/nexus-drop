import os

def create_structure():
    base_path = "."
    
    folders = [
        "src/Domain/Marketing",
        "src/Domain/Product",
        "src/Domain/SalesChannel",
        "src/Application/UseCases",
        "src/Application/Services",
        "src/Infrastructure/AI",
        "src/Infrastructure/Marketplaces",
        "src/Infrastructure/Persistence",
        "src/Infrastructure/Integrations",
        "tests",
        "docker"
    ]

    for folder in folders:
        os.makedirs(os.path.join(base_path, folder), exist_ok=True)
        with open(os.path.join(base_path, folder, "__init__.py"), "w") as f:
            pass

    # 1. Domain Frameworks (10 Passos e 7 Pecados)
    marketing_framework = '''class ImpulseFramework:
    """Implementação dos 10 Passos para Mobile-Impulse"""
    STEPS = {
        1: "TARGET_IDENTITY",     # Desejo de ser/parecer
        2: "SCROLL_STOPPER",      # Quebra de padrão visual
        3: "PAIN_REVEAL",         # Amplificação da falta (status/conforto)
        4: "TRUST_BUILDER",       # Autoridade instantânea
        5: "DREAM_PROJECTION",    # O estilo de vida Nexus
        6: "UNIQUE_MECHANISM",    # Por que este Nexus é diferente?
        7: "AUTHORITY_CHECK",     # Prova social de elite
        8: "ANCHOR_EFFECT",       # Valor percebido vs Preço de oportunidade
        9: "IRON_GUARANTEE",      # Risco zero
        10: "PULSE_CLOSE",        # Escassez e gatilho de impulso
    }

class EmotionalSins:
    """Os 7 Pecados aplicados ao Desejo Inconsciente"""
    GATILHOS = {
        "LUXURIA": "Estética, prazer visual e sensorial.",
        "INVEJA": "Status social e exclusividade (ter o que outros querem).",
        "SOBERBA": "Pertencer a uma elite, superioridade.",
        "AVAREZA": "Ganho rápido, economia de elite, segredo de preço."
    }
'''
    with open(os.path.join(base_path, "src/Domain/Marketing/frameworks.py"), "w") as f:
        f.write(marketing_framework)

    # 2. Global Product Entity (Cálculo de Arbitragem)
    product_entity = '''from dataclasses import dataclass

@dataclass
class GlobalProduct:
    id: str
    name: str
    cost_usd: float
    
    def calculate_price(self, exchange_rate: float, tax: float, fee: float, margin: float) -> float:
        """Cálculo de margem bruta global"""
        local_cost = self.cost_usd * exchange_rate
        # Fórmula: Preço = Custo / (1 - Margem - Taxas)
        final_price = local_cost / (1 - margin - fee - tax)
        return round(final_price, 2)
'''
    with open(os.path.join(base_path, "src/Domain/Product/entities.py"), "w") as f:
        f.write(product_entity)

    # 3. Exchange Rate Service
    exchange_service = '''import redis
import requests
import json

class ExchangeRateService:
    def __init__(self, redis_url: str = "redis://localhost:6379/0"):
        self.cache = redis.from_url(redis_url)

    def get_rate(self, base: str = "USD", target: str = "BRL") -> float:
        cache_key = f"rate_{base}_{target}"
        cached = self.cache.get(cache_key)
        
        if cached:
            return float(cached)
            
        # Fallback: API AwesomeAPI
        response = requests.get(f"https://economia.awesomeapi.com.br/json/last/{base}-{target}")
        rate = float(response.json()[f"{base}{target}"]["bid"])
        
        # Cache por 1 hora
        self.cache.setex(cache_key, 3600, str(rate))
        return rate
'''
    with open(os.path.join(base_path, "src/Infrastructure/Integrations/exchange_service.py"), "w") as f:
        f.write(exchange_service)

    # 4. Visual Factory (Prompts de Imagem)
    visual_factory = '''class VisualFactory:
    """Gera prompts de imagem para desejo inconsciente"""
    
    LUXURY_PROMPT_BASE = """
    Aja como um Diretor de Fotografia de marcas de luxo (Rolex, Gucci, Ferrari).
    Seu objetivo é gerar imagens de produtos que pareçam custar 10x mais.
    
    ESTILO VISUAL:
    - Iluminação: Low-key lighting, muito contraste, sombras dramáticas
    - Ambiente: Hotéis boutique, lounges privados, interiores de jatos
    - Paleta: Preto fosco, grafite, dourado metálico, azul meia-noite
    - Foco: Shallow Depth of Field, fundo desfocado (Bokeh)
    
    REGRAS:
    - Não mostre rostos: use silhuetas ou detalhes (mãos elegantes)
    - Ação Implícita: produto em uso em momento de poder
    - Qualidade: 8k, photorealistic, cinematic shot, highly detailed
    """
    
    def generate_prompt(self, product_name: str, sin: str = "INVEJA") -> str:
        return f"""
        {self.LUXURY_PROMPT_BASE}
        
        PRODUTO: {product_name}
        GATILHO: {sin}
        
        Crie uma imagem que desperte {sin.lower()} e desejo imediato no celular.
        '''
    with open(os.path.join(base_path, "src/Infrastructure/AI/visual_factory.py"), "w") as f:
        f.write(visual_factory)

    # 5. Ad Generator Service
    ad_generator = '''import google.generativeai as genai
from typing import Dict, Any

class AdGeneratorService:
    """Gera copies de anúncio usando IA e frameworks de marketing"""
    
    SYSTEM_PROMPT = """
    Aja como um mestre em Psicologia de Consumo e Sedução.
    Seu objetivo é gerar desejo inconsciente para produtos de dropshipping.
    
    REGRAS DE OURO:
    1. 93% Mobile: Use frases curtas, impacto visual imediato
    2. Desqualificação: Não implore pela venda. Sugira acesso exclusivo
    3. Cold Reading: Fale das dores como se conhecesse o usuário
    4. Sem clichês: Nada de 'descubra', 'incrível'. Use linguagem crua e elegante
    """
    
    def __init__(self, api_key: str):
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel('gemini-pro')
    
    def generate_copy(self, product_name: str, step: int, sin: str, region: str = "LATAM") -> Dict[str, str]:
        prompt = f"""
        {self.SYSTEM_PROMPT}
        
        PRODUTO: {product_name}
        PASSO: {step}
        GATILHO: {sin}
        REGIÃO: {region}
        
        Gere:
        1. headline_mobile (máx 40 chars)
        2. body_text (máx 125 chars)
        3. cta_text (máx 20 chars)
        
        Formato JSON:
        {{
            "headline_mobile": "...",
            "body_text": "...",
            "cta_text": "..."
        }}
        """
        
        response = self.model.generate_content(prompt)
        return eval(response.text)  # Simplificado para MVP
'''
    with open(os.path.join(base_path, "src/Infrastructure/AI/ad_generator.py"), "w") as f:
        f.write(ad_generator)

    # 6. Nexus Orchestrator
    orchestrator = '''from typing import Dict, List, Any
from ..Infrastructure.Integrations.exchange_service import ExchangeRateService
from ..Infrastructure.AI.ad_generator import AdGeneratorService
from ..Infrastructure.AI.visual_factory import VisualFactory
from ..Domain.Product.entities import GlobalProduct
from ..Domain.Marketing.frameworks import ImpulseFramework, EmotionalSins

class NexusOrchestrator:
    """Orquestrador principal do Nexus Drop"""
    
    def __init__(self, gemini_api_key: str):
        self.exchange_service = ExchangeRateService()
        self.ad_generator = AdGeneratorService(gemini_api_key)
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
        
        # 3. Gerar copies para diferentes gatilhos
        copies = {}
        for sin in EmotionalSins.GATILHOS.keys():
            for step in [1, 3, 6, 10]:  # Passos principais
                copy = self.ad_generator.generate_copy(
                    product.name, step, sin, "LATAM"
                )
                copies[f"{sin}_{step}"] = copy
        
        # 4. Gerar prompts de imagem
        image_prompts = {}
        for sin in EmotionalSins.GATILHOS.keys():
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
                "emotional_triggers": list(EmotionalSins.GATILHOS.keys())
            }
        }
'''
    with open(os.path.join(base_path, "src/Application/Services/nexus_orchestrator.py"), "w") as f:
        f.write(orchestrator)

    # 7. FastAPI Main
    main_py = '''from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Dict, Any

from src.Application.Services.nexus_orchestrator import NexusOrchestrator
import os

app = FastAPI(title="Nexus Drop Global API", version="1.0.0")

class ProductRequest(BaseModel):
    name: str
    cost_usd: float
    aliexpress_url: str

class CampaignResponse(BaseModel):
    product: Dict[str, Any]
    copies: Dict[str, str]
    image_prompts: Dict[str, str]
    strategy: Dict[str, Any]

# Inicialização
orchestrator = NexusOrchestrator(
    gemini_api_key=os.getenv("GEMINI_API_KEY", "sua_key_aqui")
)

@app.get("/")
def read_root():
    return {"status": "Nexus Drop Online", "engine": "ImpulseCore v1"}

@app.post("/campaign/generate", response_model=CampaignResponse)
def generate_campaign(request: ProductRequest):
    """Gera campanha completa para dropshipping global"""
    try:
        campaign = orchestrator.generate_campaign(request.dict())
        return campaign
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
def health_check():
    return {"status": "healthy", "services": "operational"}
'''
    with open(os.path.join(base_path, "src/main.py"), "w") as f:
        f.write(main_py)

    print(f"--- Estrutura do Nexus Drop criada com sucesso em: {base_path} ---")

if __name__ == "__main__":
    create_structure()
