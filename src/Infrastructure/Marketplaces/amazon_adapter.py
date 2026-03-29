# from python_amazon_sp_api import AmazonSPAPI  # Temporarily disabled
from typing import Dict, Any, List
from dataclasses import dataclass
import json

@dataclass
class AmazonProduct:
    sku: str
    product_id: str
    product_id_type: str
    condition_type: str
    price: str
    quantity: int
    description: str
    title: str
    bullet_points: List[str]
    standard_product_id: Dict[str, str]
    main_image_url: str

class AmazonAdapter:
    """Adaptador para Amazon SP-API (EUA e Europa)"""
    
    def __init__(self, 
                 refresh_token: str,
                 lwa_app_id: str,
                 lwa_client_secret: str,
                 aws_access_key: str,
                 aws_secret_key: str,
                 role_arn: str,
                 marketplace_ids: List[str]):
        
        self.sp_api = AmazonSPAPI(
            refresh_token=refresh_token,
            lwa_app_id=lwa_app_id,
            lwa_client_secret=lwa_client_secret,
            aws_access_key=aws_access_key,
            aws_secret_key=aws_secret_key,
            role_arn=role_arn,
            marketplace_ids=marketplace_ids
        )
    
    def submit_feed(self, product_data: List[AmazonProduct]) -> Dict[str, Any]:
        """Submete feed de produtos para Amazon"""
        
        # Criar XML do feed
        feed_content = self._create_product_feed_xml(product_data)
        
        response = self.sp_api.feeds.create_feed(
            feedType="_POST_PRODUCT_DATA_",
            feedContent=feed_content,
            content_type="text/xml; charset=UTF-8"
        )
        
        return response
    
    def _create_product_feed_xml(self, products: List[AmazonProduct]) -> str:
        """Cria XML no formato Amazon para upload de produtos"""
        
        xml_header = '''<?xml version="1.0" encoding="UTF-8"?>
<AmazonEnvelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="amzn-envelope.xsd">
    <Header>
        <DocumentVersion>1.01</DocumentVersion>
        <MerchantIdentifier>NEXUSDROP</MerchantIdentifier>
    </Header>
    <MessageType>Product</MessageType>'''
        
        xml_products = ""
        for product in products:
            xml_products += f'''
    <Message>
        <MessageID>{product.sku}</MessageID>
        <OperationType>Update</OperationType>
        <Product>
            <SKU>{product.sku}</SKU>
            <StandardProductID>
                <Type>{product.product_id_type}</Type>
                <Value>{product.product_id}</Value>
            </StandardProductID>
            <ProductTaxCode>A_GEN_NOTAX</ProductTaxCode>
            <DescriptionData>
                <Title>{product.title}</Title>
                <Brand>Nexus Drop</Brand>
                <Description>{product.description}</Description>
                <BulletPoint>{" ".join(product.bullet_points)}</BulletPoint>
                <MSRP currency="USD">{product.price}</MSRP>
                <Manufacturer>Nexus Drop</Manufacturer>
                <MfrPartNumber>{product.sku}</MfrPartNumber>
            </DescriptionData>
            <ProductData>
                <Health>
                    <ProductType>
                        <HealthMisc>
                            <Ingredients>Imported Premium Materials</Ingredients>
                        </HealthMisc>
                    </ProductType>
                </Health>
            </ProductData>
        </Product>
    </Message>'''
        
        xml_footer = '</AmazonEnvelope>'
        
        return xml_header + xml_products + xml_footer
    
    def submit_price_feed(self, products: List[AmazonProduct]) -> Dict[str, Any]:
        """Submete feed de preços"""
        
        feed_content = self._create_price_feed_xml(products)
        
        response = self.sp_api.feeds.create_feed(
            feedType="_POST_PRODUCT_PRICING_DATA_",
            feedContent=feed_content,
            content_type="text/xml; charset=UTF-8"
        )
        
        return response
    
    def _create_price_feed_xml(self, products: List[AmazonProduct]) -> str:
        """Cria XML de preços"""
        
        xml_header = '''<?xml version="1.0" encoding="UTF-8"?>
<AmazonEnvelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="amzn-envelope.xsd">
    <Header>
        <DocumentVersion>1.01</DocumentVersion>
        <MerchantIdentifier>NEXUSDROP</MerchantIdentifier>
    </Header>
    <MessageType>Price</MessageType>'''
        
        xml_prices = ""
        for product in products:
            xml_prices += f'''
    <Message>
        <MessageID>{product.sku}</MessageID>
        <Price>
            <SKU>{product.sku}</SKU>
            <StandardPrice currency="USD">{product.price}</StandardPrice>
        </Price>
    </Message>'''
        
        xml_footer = '</AmazonEnvelope>'
        
        return xml_header + xml_prices + xml_footer
    
    def submit_inventory_feed(self, products: List[AmazonProduct]) -> Dict[str, Any]:
        """Submete feed de inventário"""
        
        feed_content = self._create_inventory_feed_xml(products)
        
        response = self.sp_api.feeds.create_feed(
            feedType="_POST_INVENTORY_AVAILABILITY_DATA_",
            feedContent=feed_content,
            content_type="text/xml; charset=UTF-8"
        )
        
        return response
    
    def _create_inventory_feed_xml(self, products: List[AmazonProduct]) -> str:
        """Cria XML de inventário"""
        
        xml_header = '''<?xml version="1.0" encoding="UTF-8"?>
<AmazonEnvelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:noNamespaceSchemaLocation="amzn-envelope.xsd">
    <Header>
        <DocumentVersion>1.01</DocumentVersion>
        <MerchantIdentifier>NEXUSDROP</MerchantIdentifier>
    </Header>
    <MessageType>Inventory</MessageType>'''
        
        xml_inventory = ""
        for product in products:
            xml_inventory += f'''
    <Message>
        <MessageID>{product.sku}</MessageID>
        <Inventory>
            <SKU>{product.sku}</SKU>
            <Quantity>{product.quantity}</Quantity>
        </Inventory>
    </Message>'''
        
        xml_footer = '</AmazonEnvelope>'
        
        return xml_header + xml_inventory + xml_footer
