"""
Agents Package
Data cleaning and analysis agents

This package provides modular data cleaning agents organized by function:
- config: Configuration and header definitions
- helpers: Utility functions
- normalization: Data normalization agents (supplier, country, date, payment, region, plant)
- header_mapping: AI-powered header mapping and batch processing
"""

# Import configuration
from .config import HEADER_DEFINITIONS, DEFAULT_STANDARD_HEADERS

# Import helpers
from .helpers import get_client, get_model, identify_header_row, make_unique, CostTracker, _batch_ai_mapping, _find_column

# Import normalization agents
from .normalization import (
    normalize_supplier_name_agent,
    normalize_supplier_country_agent,
    add_record_id_agent,
    date_normalization_agent,
    payment_terms_agent,
    normalize_region_agent,
    normalize_plant_agent,
    normalize_spend_agent,
)

# Import header mapping functions
from .header_mapping import (
    ai_map_columns_to_standard,
    analyze_single_sheet_batch,
    analyze_sheets_agent,
    process_all_sheets,
    map_headers_for_sheet,
    map_headers_all_sheets,
    apply_header_mappings,
)

# Export all public functions
__all__ = [
    # Config
    'HEADER_DEFINITIONS',
    'DEFAULT_STANDARD_HEADERS',
    # Helpers
    'get_client',
    'get_model',
    'identify_header_row',
    'make_unique',
    # Normalization
    'normalize_supplier_name_agent',
    'normalize_supplier_country_agent',
    'add_record_id_agent',
    'date_normalization_agent',
    'payment_terms_agent',
    'normalize_region_agent',
    'normalize_plant_agent',
    'normalize_spend_agent',
    # Header Mapping
    'ai_map_columns_to_standard',
    'analyze_single_sheet_batch',
    'analyze_sheets_agent',
    'process_all_sheets',
    'map_headers_for_sheet',
    'map_headers_all_sheets',
    'apply_header_mappings',
]
