from dataclasses import dataclass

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
