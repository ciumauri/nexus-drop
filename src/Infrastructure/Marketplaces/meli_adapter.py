import requests
from typing import Dict, Any, List
from dataclasses import dataclass

@dataclass
class MeliProduct:
    title: str
    price: float
    currency_id: str
    available_quantity: int
    buying_mode: str
    listing_type_id: str
    condition: str
    description: str
    pictures: List[Dict[str, str]]

class MercadoLivreAdapter:
    """Adaptador para API do Mercado Livre Brasil"""
    
    def __init__(self, client_id: str, client_secret: str, access_token: str):
        self.client_id = client_id
        self.client_secret = client_secret
        self.access_token = access_token
        self.base_url = "https://api.mercadolibre.com"
    
    def publish_product(self, product: MeliProduct, category_id: str = "MLB12345") -> Dict[str, Any]:
        """Publica produto no Mercado Livre"""
        
        # Mapear categoria baseada no tipo de produto
        if "relogio" in product.title.lower() or "watch" in product.title.lower():
            category_id = "MLB1743"  # Relógios
        elif "anel" in product.title.lower() or "ring" in product.title.lower():
            category_id = "MLB1575"  # Anéis
        elif "fone" in product.title.lower() or "headphone" in product.title.lower():
            category_id = "MLB1055"  # Fones
        
        payload = {
            "title": product.title,
            "category_id": category_id,
            "price": product.price,
            "currency_id": product.currency_id,
            "available_quantity": product.available_quantity,
            "buying_mode": product.buying_mode,
            "listing_type_id": product.listing_type_id,
            "condition": product.condition,
            "description": product.description,
            "pictures": product.pictures,
            "attributes": [
                {"id": "BRAND", "value_name": "Nexus Drop"},
                {"id": "MODEL", "value_name": "Exclusive Edition"}
            ]
        }
        
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Content-Type": "application/json"
        }
        
        response = requests.post(
            f"{self.base_url}/items",
            json=payload,
            headers=headers
        )
        
        if response.status_code == 201:
            return response.json()
        else:
            raise Exception(f"Erro ao publicar: {response.text}")
    
    def get_category_suggestions(self, title: str) -> List[Dict[str, Any]]:
        """Sugere categorias baseadas no título"""
        url = f"{self.base_url}/sites/MLB/category_predictor/predict"
        params = {"title": title, "limit": 3}
        
        response = requests.get(url, params=params)
        if response.status_code == 200:
            return response.json()
        return []
    
    def upload_image(self, image_url: str) -> str:
        """Faz upload de imagem e retorna URL"""
        # No MVP, vamos usar URLs diretas
        # Em produção, implementar upload real
        return image_url
