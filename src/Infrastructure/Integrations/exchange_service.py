import os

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
        response = requests.get(f"https://economia.awesomeapi.com.br/json/last/{base}-{target}")
        rate = float(response.json()[f"{base}{target}"]["bid"])
        
        # Cache por 1 hora
        self.cache.setex(cache_key, 3600, str(rate))
        return rate
