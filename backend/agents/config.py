"""
Configuration Module
Standard headers and definitions for data cleaning agents
"""

from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Header definitions for better AI understanding during mapping
HEADER_DEFINITIONS = {
    "BCN LEVEL 1": "Bain spend categorization - Level 1 (Direct, Indirect & Non-Procurable Spend)",
    "BCN LEVEL 2": "Bain spend categorization - Level 2",
    "BCN LEVEL 3": "Bain spend categorization - Level 3",
    "BCN LEVEL 4": "Bain spend categorization - Level 4",
    "REGION": "Geographic region where the spend or activity occurred",
    "BUSINESS ENTITY": "Legal or operating unit within the organization responsible for the spend",
    "Contract Effective Date": "Date when the contract becomes active",
    "Contract Expiration Date": "Date when the contract expires",
    "Contract Status": "Current status of the contract (e.g., active, expired, terminated)",
    "CONTRACTNR": "Unique identifier or number assigned to the contract",
    "INVOICE DATE": "Date the invoice was issued by the supplier",
    "INVOICE NO.": "Unique invoice number provided by the supplier",
    "MATERIAL DESCRIPTION": "Description of the product or service purchased",
    "MATERIALNUMBER": "Unique identifier or SKU for the product or material",
    "SUPPLIER NAME_N": "Standardized supplier name used across all data sources",
    "SUPPLIER COUNTRY_N": "Country where the supplier is based",
    "On/Off Contract": "Indicates whether the purchase was made under an existing contract",
    "ORDER DATE": "Date when the purchase order was created",
    "PAYMENT TERMS_N": "Standardized payment terms (in days) agreed with the supplier",
    "PLANT CODE_N": "Standardized code representing the purchasing site or location",
    "PLANT COUNTRY_N": "Country where the purchasing site is located",
    "PLANT NAME_N": "Standardized name of the purchasing site or plant",
    "PURCHASEORDER": "Unique purchase order number linked to the transaction",
    "QUANTITY": "Invoice Quantity",
    "UOM": "Unit of measure used for the quantity (e.g. each, kg, hours)",
    "RECEIPT DATE": "Date when the goods or services were received",
    "Scope": "Indicates whether the spend is included in or excluded from analysis scope (In-scope and Out-of-scope spend)",
    "UNIT PRICE": "Price per unit of the product or service",
    "LEAD TIME (DAYS)": "Number of days between order placement and receipt",
    "PO/NonPO": "Indicates whether the spend is linked to a purchase order",
    "SPEND AMOUNT CONVERTED_REPORTING": "Spend amount converted to the reporting currency",
    "LCC/RoW TAG": "Indicates whether the spend is in a Low-Cost Country (LCC) or the Rest of World (RoW) for cost and sourcing analysis",
    "CATEGORY SAVINGS POTENTIAL - BOTTOM QUARTILE": "Potential savings based on bottom quartile benchmarking",
    "CATEGORY SAVINGS POTENTIAL - TOP QUARTILE": "Potential savings based on top quartile benchmarking",
    "CATEGORY SPEND - INDUSTRY BOTTOM QUARTILE": "Industry benchmark spend at bottom quartile",
    "CATEGORY SPEND - INDUSTRY MEDIAN": "Industry benchmark spend at median",
    "CATEGORY SPEND - INDUSTRY TOP QUARTILE": "Industry benchmark spend at top quartile",
}

# Derive standard headers list from definitions dictionary (maintains order)
DEFAULT_STANDARD_HEADERS = list(HEADER_DEFINITIONS.keys())
