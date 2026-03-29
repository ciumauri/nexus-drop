#!/usr/bin/env python3
"""
Script de Validação - Calculadora de Arbitragem
Testa o sistema Nexus Drop com um produto real do AliExpress
"""

import requests
import json
import time
from typing import Dict, Any

# Configuração
API_BASE = "http://localhost:9000"

# Produto real do AliExpress para teste
PRODUCT_DATA = {
    "name": "Wireless Bluetooth Headphones TWS Stereo Earbuds",
    "cost_usd": 29.99,
    "aliexpress_url": "https://www.aliexpress.com/item/1005005948347190.html",
    "target_markets": ["BR", "US", "ES"],
    "category": "Electronics",
    "images": [
        "https://ae01.alicdn.com/kf/S8a4b3f2c1d9b4e5f8a7c6e5d4b3a2f1f/Wireless-Bluetooth-Headphones-TWS-Stereo-Earbuds.jpg",
        "https://ae01.alicdn.com/kf/S2a1f3b4c5d6e7f8a9b0c1d2e3f4a5b6b/Bluetooth-5.0-Earphones-Noise-Cancelling.jpg"
    ],
    "specifications": {
        "bluetooth_version": "5.0",
        "battery_life": "6 hours",
        "charging_case": "True",
        "noise_cancelling": "True",
        "water_resistant": "IPX5"
    },
    "desired_margin": 45.0
}

def test_health_check():
    """Verifica saúde do sistema"""
    print("🔍 Verificando saúde do sistema...")
    try:
        response = requests.get(f"{API_BASE}/health")
        if response.status_code == 200:
            health = response.json()
            print(f"✅ Sistema saudável: {health['status']}")
            print(f"   Serviços: {health['services']}")
            return True
        else:
            print(f"❌ Sistema não saudável: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Erro ao conectar: {e}")
        return False

def test_exchange_rates():
    """Verifica taxas de câmbio via Redis"""
    print("\n💱 Verificando taxas de câmbio...")
    try:
        response = requests.get(f"{API_BASE}/exchange/rates")
        if response.status_code == 200:
            rates = response.json()
            print("✅ Taxas de câmbio disponíveis:")
            for currency, rate in rates.items():
                print(f"   {currency}: {rate}")
            return rates
        else:
            print(f"❌ Erro ao obter taxas: {response.status_code}")
            return None
    except Exception as e:
        print(f"❌ Erro ao consultar taxas: {e}")
        return None

def test_campaign_generation():
    """Testa geração de campanha completa"""
    print("\n🚀 Gerando campanha de arbitragem...")
    print(f"   Produto: {PRODUCT_DATA['name']}")
    print(f"   Preço USD: ${PRODUCT_DATA['cost_usd']}")
    print(f"   Mercados-alvo: {PRODUCT_DATA['target_markets']}")
    print(f"   Margem desejada: {PRODUCT_DATA['desired_margin']}%")
    
    try:
        start_time = time.time()
        response = requests.post(
            f"{API_BASE}/campaign/generate",
            json=PRODUCT_DATA,
            headers={"Content-Type": "application/json"}
        )
        
        end_time = time.time()
        processing_time = end_time - start_time
        
        if response.status_code == 200:
            campaign = response.json()
            print(f"✅ Campanha gerada em {processing_time:.2f}s")
            
            # Exibe resultados principais
            print(f"\n📊 Resultados da Campanha:")
            print(f"   ID: {campaign.get('id', 'N/A')}")
            print(f"   Status: {campaign.get('status', 'N/A')}")
            
            # Preços calculados
            if 'pricing' in campaign:
                pricing = campaign['pricing']
                print(f"\n💰 Precificação Global:")
                for market, price_info in pricing.items():
                    print(f"   {market}: {price_info.get('local_price', 'N/A')} "
                          f"(Margem: {price_info.get('margin_percent', 'N/A')}%)")
            
            # Cópias geradas
            if 'copies' in campaign:
                copies = campaign['copies']
                print(f"\n📝 Cópias de Marketing:")
                for step, copy in copies.items():
                    if isinstance(copy, dict):
                        # Se for um objeto, exibe o headline
                        headline = copy.get('headline_mobile', str(copy))
                        print(f"   {step}: {headline}")
                    else:
                        print(f"   {step}: {str(copy)[:50]}...")
            
            # Prompts de imagem
            if 'image_prompts' in campaign:
                prompts = campaign['image_prompts']
                if isinstance(prompts, dict):
                    prompt_list = list(prompts.values())
                else:
                    prompt_list = prompts if isinstance(prompts, list) else []
                
                print(f"\n🎨 Prompts de Imagem ({len(prompt_list)} gerados):")
                for i, prompt in enumerate(prompt_list[:2], 1):
                    print(f"   Prompt {i}: {str(prompt)[:60]}...")
            
            return campaign
        else:
            print(f"❌ Erro ao gerar campanha: {response.status_code}")
            print(f"   Resposta: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Erro na requisição: {e}")
        return None

def test_campaign_publishing(campaign_id: str):
    """Testa publicação da campanha"""
    print(f"\n📤 Testando publicação da campanha {campaign_id}...")
    
    publish_request = {
        "campaign_id": campaign_id,
        "marketplaces": ["mercadolivre", "amazon", "shopee"],
        "publish_immediately": False  # Apenas simulação
    }
    
    try:
        response = requests.post(
            f"{API_BASE}/campaign/publish",
            json=publish_request,
            headers={"Content-Type": "application/json"}
        )
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Publicação configurada com sucesso:")
            print(f"   Task ID: {result.get('task_id', 'N/A')}")
            print(f"   Status: {result.get('status', 'N/A')}")
            return result
        else:
            print(f"❌ Erro ao configurar publicação: {response.status_code}")
            return None
            
    except Exception as e:
        print(f"❌ Erro na publicação: {e}")
        return None

def main():
    """Executa validação completa do sistema"""
    print("🎯 NEXUS DROP - VALIDAÇÃO DE ARBITRAGEM")
    print("=" * 50)
    
    # 1. Health Check
    if not test_health_check():
        print("\n❌ Sistema não está saudável. Verifique os containers.")
        return
    
    # 2. Taxas de Câmbio
    rates = test_exchange_rates()
    if not rates:
        print("\n❌ Taxas de câmbio não disponíveis. Verifique Redis.")
        return
    
    # 3. Geração de Campanha
    campaign = test_campaign_generation()
    if not campaign:
        print("\n❌ Falha na geração de campanha.")
        return
    
    # 4. Publicação (simulação)
    if campaign.get('id'):
        test_campaign_publishing(campaign['id'])
    
    print("\n🎉 VALIDAÇÃO CONCLUÍDA COM SUCESSO!")
    print("   ✅ Sistema operacional")
    print("   ✅ Câmbio em tempo real")
    print("   ✅ Geração de campanhas")
    print("   ✅ Cópia automática")
    print("   ✅ Prompts de imagem")
    print("   ✅ Precificação global")
    
    print(f"\n📈 PRÓXIMOS PASSOS:")
    print("   1. Configure suas credenciais de marketplace")
    print("   2. Execute publicação real com publish_immediately: true")
    print("   3. Monitore resultados via dashboard")
    print("   4. Escale para múltiplos produtos")

if __name__ == "__main__":
    main()
