import google.generativeai as genai
from groq import Groq
from typing import Dict, Any, List
import os
import json

class AdGeneratorService:
    """Serviço de geração de anúncios com múltiplas IAs"""
    
    def __init__(self, gemini_api_key: str = None, groq_api_key: str = None):
        # Inicializar Gemini
        self.gemini_api_key = gemini_api_key or os.getenv("GEMINI_API_KEY")
        if self.gemini_api_key:
            genai.configure(api_key=self.gemini_api_key)
            self.gemini_model = genai.GenerativeModel('gemini-pro')
        
        # Inicializar Groq
        self.groq_api_key = groq_api_key or os.getenv("GROQ_API_KEY")
        if self.groq_api_key:
            self.groq_client = Groq(api_key=self.groq_api_key)
        
        # Estratégia preferencial (pode ser dinâmica)
        self.preferred_ai = "groq" if self.groq_api_key else "gemini"
    
    def generate_copy(self, 
                     product_name: str, 
                     step: int, 
                     sin: str, 
                     region: str = "LATAM",
                     ai_provider: str = None) -> Dict[str, str]:
        """
        Gera copy usando o provider especificado ou preferência
        
        Args:
            product_name: Nome do produto
            step: Passo do framework
            sin: Pecado capital
            region: Região alvo
            ai_provider: "gemini", "groq" ou None (auto)
        """
        
        provider = ai_provider or self.preferred_ai
        
        if provider == "groq" and self.groq_api_key:
            return self._generate_with_groq(product_name, step, sin, region)
        elif provider == "gemini" and self.gemini_api_key:
            return self._generate_with_gemini(product_name, step, sin, region)
        else:
            # Fallback se provider preferido não estiver disponível
            if provider == "groq":
                return self._generate_with_gemini(product_name, step, sin, region)
            else:
                return self._generate_with_groq(product_name, step, sin, region)
    
    def generate_multiple_variations(self, 
                                   product_name: str, 
                                   step: int, 
                                   sin: str,
                                   count: int = 3,
                                   ai_provider: str = None) -> List[Dict[str, str]]:
        """Gera múltiplas variações para A/B testing"""
        
        provider = ai_provider or self.preferred_ai
        
        if provider == "groq" and self.groq_api_key:
            return self._generate_variations_groq(product_name, step, sin, count)
        else:
            return self._generate_variations_gemini(product_name, step, sin, count)
    
    def _generate_with_groq(self, product_name: str, step: int, sin: str, region: str) -> Dict[str, str]:
        """Geração usando Groq API"""
        
        system_prompt = """
        Você é um especialista em copywriting para dropshipping de alta performance.
        
        REGRAS ESSENCIAIS:
        1. Mobile-first: máximo 40 chars no título, 125 no corpo
        2. Use gatilhos psicológicos dos 7 pecados capitais
        3. Linguagem direta, sem clichês
        4. Foque em desejo inconsciente e status
        5. Sempre inclua CTA claro
        
        Retorne SEMPRE em formato JSON com:
        {
            "headline_mobile": "título curto",
            "body_text": "texto principal", 
            "cta_text": "chamada para ação"
        }
        """
        
        user_prompt = f"""
        PRODUTO: {product_name}
        PASSO: {step}
        GATILHO: {sin}
        REGIÃO: {region}
        
        Gere copy otimizada para celular.
        """
        
        try:
            response = self.groq_client.chat.completions.create(
                model="llama3-8b-8192",  # Modelo rápido
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.7,
                max_tokens=200,
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            result = json.loads(content)
            
            return {
                "headline_mobile": result.get("headline_mobile", ""),
                "body_text": result.get("body_text", ""),
                "cta_text": result.get("cta_text", "")
            }
            
        except Exception as e:
            print(f"Erro Groq: {e}")
            return self._fallback_copy(product_name, sin)
    
    def _generate_with_gemini(self, product_name: str, step: int, sin: str, region: str) -> Dict[str, str]:
        """Geração usando Gemini API (fallback original)"""
        
        system_prompt = """
        Aja como um mestre em Psicologia de Consumo e Sedução.
        Seu objetivo é gerar desejo inconsciente para produtos de dropshipping.
        
        REGRAS DE OURO:
        1. 93% Mobile: Use frases curtas, impacto visual imediato
        2. Desqualificação: Não implore pela venda
        3. Cold Reading: Fale das dores como se conhecesse o usuário
        4. Sem clichês: Nada de 'descubra', 'incrível'
        
        Formato JSON:
        {
            "headline_mobile": "...",
            "body_text": "...",
            "cta_text": "..."
        }
        """
        
        prompt = f"""
        {system_prompt}
        
        PRODUTO: {product_name}
        PASSO: {step}
        GATILHO: {sin}
        REGIÃO: {region}
        """
        
        try:
            response = self.gemini_model.generate_content(prompt)
            return eval(response.text)  # Simplificado para MVP
        except Exception as e:
            print(f"Erro Gemini: {e}")
            return self._fallback_copy(product_name, sin)
    
    def _generate_variations_groq(self, product_name: str, step: int, sin: str, count: int) -> List[Dict[str, str]]:
        """Variações usando Groq (mais rápido e barato)"""
        
        variations = []
        
        for i in range(count):
            try:
                response = self.groq_client.chat.completions.create(
                    model="llama3-8b-8192",
                    messages=[
                        {"role": "system", "content": "Copy expert para dropshipping. Retorne JSON com headline_mobile, body_text, cta_text."},
                        {"role": "user", "content": f"Variação {i+1} para {product_name} com gatilho {sin}"}
                    ],
                    temperature=0.8,
                    max_tokens=150,
                    response_format={"type": "json_object"}
                )
                
                content = response.choices[0].message.content
                result = json.loads(content)
                
                variations.append({
                    "headline_mobile": result.get("headline_mobile", ""),
                    "body_text": result.get("body_text", ""),
                    "cta_text": result.get("cta_text", ""),
                    "variation": i+1,
                    "ai_provider": "groq"
                })
                
            except Exception as e:
                print(f"Erro variação Groq {i+1}: {e}")
                variations.append(self._fallback_copy(product_name, sin))
        
        return variations
    
    def _generate_variations_gemini(self, product_name: str, step: int, sin: str, count: int) -> List[Dict[str, str]]:
        """Variações usando Gemini"""
        
        variations = []
        
        for i in range(count):
            try:
                prompt = f"""
                Gere variação {i+1} de copy para {product_name}.
                Gatilho: {sin}
                Formato JSON: headline_mobile, body_text, cta_text
                """
                
                response = self.gemini_model.generate_content(prompt)
                result = eval(response.text)
                
                variations.append({
                    **result,
                    "variation": i+1,
                    "ai_provider": "gemini"
                })
                
            except Exception as e:
                print(f"Erro variação Gemini {i+1}: {e}")
                variations.append(self._fallback_copy(product_name, sin))
        
        return variations
    
    def _fallback_copy(self, product_name: str, sin: str) -> Dict[str, str]:
        """Copy de fallback"""
        fallbacks = {
            "LUXURIA": {
                "headline_mobile": "Luxo Exclusivo",
                "body_text": f"{product_name} para quem exige o melhor",
                "cta_text": "Garantir Agora"
            },
            "INVEJA": {
                "headline_mobile": "Acesso VIP",
                "body_text": f"Enquanto eles esperam, você tem {product_name}",
                "cta_text": "Ser Exclusivo"
            },
            "SOBERBA": {
                "headline_mobile": "Nível Superior",
                "body_text": f"{product_name} não é para qualquer um",
                "cta_text": "Provar Seu Valor"
            },
            "AVAREZA": {
                "headline_mobile": "Oportunidade Única",
                "body_text": f"{product_name} com preço exclusivo",
                "cta_text": "Aproveitar Agora"
            }
        }
        
        return fallbacks.get(sin, {
            "headline_mobile": "Premium Exclusivo",
            "body_text": f"Produto exclusivo: {product_name}",
            "cta_text": "Comprar Agora"
        })
    
    def get_ai_status(self) -> Dict[str, bool]:
        """Verifica quais APIs estão disponíveis"""
        return {
            "gemini": bool(self.gemini_api_key),
            "groq": bool(self.groq_api_key),
            "preferred": self.preferred_ai
        }
