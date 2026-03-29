import os
import time
from typing import Dict, Optional

import redis
import requests


class ExchangeRateService:
    def __init__(self, redis_url: str | None = None):
        url = redis_url or os.getenv("REDIS_URL", "redis://localhost:6379/0")
        self.cache = redis.from_url(url)

    def get_rate(self, base: str = "USD", target: str = "BRL") -> float:
        cache_key = f"rate_{base}_{target}"
        cached = self.cache.get(cache_key)
        
        if cached:
            return float(cached)
            
        # Fallback: API AwesomeAPI
        try:
            response = requests.get(f"https://economia.awesomeapi.com.br/json/last/{base}-{target}")
            rate = float(response.json()[f"{base}{target}"]["bid"])
            
            # Cache por 1 hora
            self.cache.setex(cache_key, 3600, str(rate))
            return rate
        except:
            # Valores padrão em caso de falha
            default_rates = {
                ("USD", "BRL"): 5.45,
                ("USD", "EUR"): 0.92,
                ("USD", "ARS"): 890.50,
                ("USD", "MXN"): 17.15,
                ("USD", "COP"): 3920.0
            }
            return default_rates.get((base, target), 1.0)
    
    def set_rate(self, base: str, target: str, rate: float):
        """Define uma taxa de câmbio manualmente"""
        cache_key = f"rate_{base}_{target}"
        self.cache.setex(cache_key, 3600, str(rate))
        self.cache.set("last_update", str(time.time()))
    
    def get_all_rates(self) -> Dict[str, float]:
        """Retorna todas as taxas de câmbio cacheadas"""
        rates = {}
        keys = self.cache.keys("rate_*")
        
        for key in keys:
            key_str = key.decode('utf-8')
            parts = key_str.split('_')
            if len(parts) == 3:
                _, base, target = parts
                rate = self.cache.get(key)
                if rate:
                    rates[f"{base}_{target}"] = float(rate)
        
        return rates
    
    def get_last_update(self) -> Optional[str]:
        """Retorna timestamp da última atualização"""
        last_update = self.cache.get("last_update")
        return last_update.decode('utf-8') if last_update else None
