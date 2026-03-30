from typing import Dict, Any, List
import os
import json

class GroqAdapter:
    """Adaptador para API Groq - alta velocidade para geração de copies"""
    
    def __init__(self, api_key: str = None):
        self.api_key = api_key or os.getenv("GROQ_API_KEY")
        if not self.api_key:
            raise ValueError("GROQ_API_KEY não configurada")
        try:
            from groq import Groq
        except ImportError as e:
            raise ImportError(
                "Instale o pacote groq: pip install groq (ou pydantic-ai, que o inclui)."
            ) from e
        self.client = Groq(api_key=self.api_key)
        
        # Modelos disponíveis Groq (escolha baseada no uso)
        self.models = {
            "fast": "llama3-8b-8192",      # Mais rápido e barato
            "balanced": "llama3-70b-8192",  # Bom equilíbrio
            "quality": "mixtral-8x7b-32768" # Melhor qualidade
        }
    
    def generate_copy(self, 
                     product_name: str, 
                     step: int, 
                     sin: str, 
                     region: str = "LATAM",
                     model_type: str = "fast") -> Dict[str, str]:
        """
        Gera copy de anúncio usando Groq
        
        Args:
            product_name: Nome do produto
            step: Passo do framework (1-10)
            sin: Pecado capital (LUXURIA, INVEJA, etc.)
            region: Região alvo
            model_type: Tipo de modelo (fast, balanced, quality)
        """
        
        model = self.models.get(model_type, self.models["fast"])
        
        system_prompt = self._get_system_prompt()
        user_prompt = self._build_prompt(product_name, step, sin, region)
        
        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.7,
                max_tokens=200,  # Curto para mobile
                response_format={"type": "json_object"}
            )
            
            content = response.choices[0].message.content
            
            # Parse JSON response
            try:
                result = json.loads(content)
                return {
                    "headline_mobile": result.get("headline_mobile", ""),
                    "body_text": result.get("body_text", ""),
                    "cta_text": result.get("cta_text", "")
                }
            except json.JSONDecodeError:
                # Fallback se JSON falhar
                return {
                    "headline_mobile": "Premium Exclusivo",
                    "body_text": content[:125],
                    "cta_text": "Comprar Agora"
                }
                
        except Exception as e:
            print(f"Erro na API Groq: {e}")
            # Fallback básico
            return self._fallback_copy(product_name, sin)
    
    def generate_multiple_variations(self, 
                                   product_name: str, 
                                   step: int, 
                                   sin: str,
                                   count: int = 3) -> List[Dict[str, str]]:
        """Gera múltiplas variações para A/B testing"""
        
        variations = []
        model = self.models["fast"]  # Usar modelo rápido para variações
        
        system_prompt = self._get_system_prompt()
        base_prompt = self._build_prompt(product_name, step, sin, "LATAM")
        
        for i in range(count):
            try:
                response = self.client.chat.completions.create(
                    model=model,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": f"{base_prompt}\n\nVariação {i+1}: Seja criativo e diferente."}
                    ],
                    temperature=0.8,  # Mais criatividade nas variações
                    max_tokens=150,
                    response_format={"type": "json_object"}
                )
                
                content = response.choices[0].message.content
                
                try:
                    result = json.loads(content)
                    variations.append({
                        "headline_mobile": result.get("headline_mobile", ""),
                        "body_text": result.get("body_text", ""),
                        "cta_text": result.get("cta_text", ""),
                        "variation": i+1
                    })
                except json.JSONDecodeError:
                    variations.append(self._fallback_copy(product_name, sin))
                    
            except Exception as e:
                print(f"Erro na variação {i+1}: {e}")
                variations.append(self._fallback_copy(product_name, sin))
        
        return variations
    
    def _get_system_prompt(self) -> str:
        """System prompt otimizado para Groq"""
        return """
        Você é um especialista em copywriting para dropshipping de alta performance.
        
        REGRAS ESSENCIAIS:
        1. Mobile-first: máximo 40 chars no título, 125 no corpo
        2. Use gatilhos psicológicos dos 7 pecados capitais
        3. Linguagem direta, sem clichês ("incrível", "revolucionário")
        4. Foque em desejo inconsciente e status
        5. Sempre inclua CTA claro
        
        FRAMEWORK DE 10 PASSOS:
        1. TARGET_IDENTITY - Desejo de ser/parecer
        3. PAIN_REVEAL - Amplificar a falta
        6. UNIQUE_MECHANISM - Diferencial exclusivo
        10. PULSE_CLOSE - Escassez e urgência
        
        Retorne SEMPRE em formato JSON com:
        {
            "headline_mobile": "título curto e impactante",
            "body_text": "texto principal que gera desejo",
            "cta_text": "chamada para ação"
        }
        """
    
    def _build_prompt(self, product_name: str, step: int, sin: str, region: str) -> str:
        """Constroi prompt específico"""
        return f"""
        PRODUTO: {product_name}
        PASSO DO FRAMEWORK: {step}
        GATILHO EMOCIONAL: {sin}
        REGIÃO: {region}
        
        Gere copy otimizada para celular que ataque o desejo inconsciente.
        Use técnicas de "The Game" (desqualificação e exclusividade).
        """
    
    def _fallback_copy(self, product_name: str, sin: str) -> Dict[str, str]:
        """Copy de fallback se API falhar"""
        fallbacks = {
            "LUXURIA": {
                "headline_mobile": "Luxuoso & Exclusivo",
                "body_text": f"{product_name} para quem aprecia o melhor",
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
                "body_text": f"{product_name} com preço que não vai repetir",
                "cta_text": "Aproveitar Agora"
            }
        }
        
        return fallbacks.get(sin, {
            "headline_mobile": "Premium Exclusivo",
            "body_text": f"Produto exclusivo: {product_name}",
            "cta_text": "Comprar Agora"
        })
