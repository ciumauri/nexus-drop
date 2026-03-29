import google.generativeai as genai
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
