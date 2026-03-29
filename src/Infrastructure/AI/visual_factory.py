class VisualFactory:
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
        
        Estilo: Fotografia de luxo para mobile, 93% de visualização acontece no celular.
        """
        