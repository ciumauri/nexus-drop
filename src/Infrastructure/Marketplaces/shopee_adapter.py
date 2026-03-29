import hashlib
import hmac
import requests
import time
from typing import Dict, Any, List
from dataclasses import dataclass

@dataclass
class ShopeeProduct:
    item_name: str
    description: str
    original_price: float
    current_price: float
    stock: int
    item_status: str
    category_id: int
    images: List[str]
    logistics: Dict[str, Any]

class ShopeeAdapter:
    """Adaptador para Shopee Open Platform (Brasil e Global)"""
    
    def __init__(self, partner_id: str, partner_key: str, shop_id: int = None):
        self.partner_id = partner_id
        self.partner_key = partner_key
        self.shop_id = shop_id
        self.base_url = "https://partner.shopeemobile.com"
    
    def _generate_signature(self, path: str, body: str = "") -> str:
        """Gera assinatura HMAC para autenticação"""
        timestamp = str(int(time.time()))
        base_string = f"{self.partner_id}{path}{timestamp}{body}"
        
        signature = hmac.new(
            self.partner_key.encode(),
            base_string.encode(),
            hashlib.sha256
        ).hexdigest()
        
        return f"{signature}&timestamp={timestamp}"
    
    def get_access_token(self, code: str, shop_id: int) -> Dict[str, Any]:
        """Obtém access token usando código de autorização"""
        path = "/api/v2/auth/token/get"
        
        body = {
            "code": code,
            "shop_id": shop_id,
            "partner_id": int(self.partner_id)
        }
        
        signature = self._generate_signature(path, str(body))
        
        response = requests.post(
            f"{self.base_url}{path}?partner_id={self.partner_id}&signature={signature}",
            json=body
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Erro ao obter token: {response.text}")
    
    def upload_image(self, image_url: str, access_token: str) -> str:
        """Faz upload de imagem para Shopee"""
        path = "/api/v2/media_space/upload_image"
        
        # Para MVP, vamos usar URL direta
        # Em produção, implementar upload real
        signature = self._generate_signature(path)
        
        response = requests.post(
            f"{self.base_url}{path}?partner_id={self.partner_id}&signature={signature}&access_token={access_token}",
            json={"image_url": image_url}
        )
        
        if response.status_code == 200:
            return response.json().get("image_info", {}).get("image_url", image_url)
        return image_url
    
    def add_item(self, product: ShopeeProduct, access_token: str) -> Dict[str, Any]:
        """Adiciona produto na Shopee"""
        path = "/api/v2/product/add_item"
        
        body = {
            "item_name": product.item_name,
            "description": product.description,
            "original_price": product.original_price,
            "current_price": product.current_price,
            "stock": product.stock,
            "item_status": product.item_status,
            "category_id": product.category_id,
            "image": {"image_url_list": product.images},
            "logistics": product.logistics,
            "pre_order": {"is_pre_order": False},
            "size_chart": "no",
            "sale_status": 1,
            "item_dangerous": 0
        }
        
        signature = self._generate_signature(path, str(body))
        
        response = requests.post(
            f"{self.base_url}{path}?partner_id={self.partner_id}&signature={signature}&access_token={access_token}",
            json=body
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Erro ao adicionar produto: {response.text}")
    
    def get_categories(self, access_token: str) -> List[Dict[str, Any]]:
        """Lista categorias disponíveis"""
        path = "/api/v2/product/get_category_list"
        
        signature = self._generate_signature(path)
        
        response = requests.get(
            f"{self.base_url}{path}?partner_id={self.partner_id}&signature={signature}&access_token={access_token}"
        )
        
        if response.status_code == 200:
            return response.json().get("data", {}).get("category_list", [])
        return []
    
    def update_price(self, item_id: str, new_price: float, access_token: str) -> Dict[str, Any]:
        """Atualiza preço de um produto"""
        path = "/api/v2/product/update_price"
        
        body = {
            "item_id": item_id,
            "price_list": [
                {
                    "model_id": 0,
                    "original_price": new_price,
                    "current_price": new_price
                }
            ]
        }
        
        signature = self._generate_signature(path, str(body))
        
        response = requests.post(
            f"{self.base_url}{path}?partner_id={self.partner_id}&signature={signature}&access_token={access_token}",
            json=body
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Erro ao atualizar preço: {response.text}")
    
    def update_stock(self, item_id: str, new_stock: int, access_token: str) -> Dict[str, Any]:
        """Atualiza estoque de um produto"""
        path = "/api/v2/product/update_stock"
        
        body = {
            "item_id": item_id,
            "stock_list": [
                {
                    "model_id": 0,
                    "stock": new_stock
                }
            ]
        }
        
        signature = self._generate_signature(path, str(body))
        
        response = requests.post(
            f"{self.base_url}{path}?partner_id={self.partner_id}&signature={signature}&access_token={access_token}",
            json=body
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            raise Exception(f"Erro ao atualizar estoque: {response.text}")
