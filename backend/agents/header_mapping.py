"""
Header Mapping Module
AI-powered header mapping and batch processing functions
"""

import pandas as pd
import json
import re
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from .helpers import get_client, get_model
from .config import DEFAULT_STANDARD_HEADERS, HEADER_DEFINITIONS

def ai_map_columns_to_standard(actual_columns, required_fields, api_key):
    """
    Use AI to intelligently map actual column names to required standard fields
    
    Args:
        actual_columns: List of actual column names from data
        required_fields: List of required standard field names
        api_key: OpenAI API key
    
    Returns:
        dict: {required_field: actual_column_name or None}
    """
    # More robust check for API key
    if not api_key or api_key.strip() == "":
        print("      [WARN] No valid API key provided - using basic fuzzy matching")
        return {}
    
    try:
        print(f"      [AI] Initializing AI client...")
        print(f"      [KEY] API Key: {api_key[:15]}... (length: {len(api_key)})")
        client = get_client(api_key)
        
        # Prepare prompt for AI -- strict exact matching
        prompt = f"""You are a data column matching expert. Find the EXACT matching actual column for each required standard field.

ACTUAL COLUMNS IN DATA ({len(actual_columns)} columns):
{chr(10).join(f'- {col}' for col in sorted(actual_columns))}

REQUIRED STANDARD FIELDS ({len(required_fields)} fields):
{chr(10).join(f'- {field}' for field in sorted(required_fields))}

MATCHING RULES (STRICT):
1. Only match if the actual column clearly represents the SAME data field.
2. The actual column name must be an EXACT or very close variant of the required field:
   - Case differences are OK: "bcn level 1" = "BCN LEVEL 1"
   - Minor formatting differences are OK: "BCN_LEVEL_1" = "BCN LEVEL 1", "Invoice Date" = "INVOICE DATE"
   - Known suffixes from normalization are OK: "SUPPLIER_NAME_BAIN" = "NORMALIZED SUPPLIER NAME_BAIN"
   - "SUPPLIER COUNTRY_N" or "SUPPLIER COUNTRY NORMALIZED" = "SUPPLIER COUNTRY NORMALIZED"
   - "PLANT CODE_N" or "PLANT CODE_NORMALIZED" = "PLANT CODE_NORMALIZED"
   - "PAYMENT TERMS_N" = "PAYMENT TERMS_NORMALIZED"
3. DO NOT match loosely or semantically:
   - "Vendor" does NOT match "NORMALIZED SUPPLIER NAME_BAIN"
   - "Category" does NOT match "BCN LEVEL 1"
   - "Amount" does NOT match "UNIT PRICE"
   - "Date" alone does NOT match "INVOICE DATE" or "ORDER DATE"
4. If no exact/close match exists, return null. Do NOT guess.
5. Each actual column can only be mapped to ONE required field.

Return JSON with ALL required fields as keys:
{{
  "REQUIRED_FIELD_1": "Exact Matching Actual Column",
  "REQUIRED_FIELD_2": null,
  ...
}}

IMPORTANT: Return a mapping for ALL {len(required_fields)} required fields. Use null when no exact match found."""
        
        print(f"      [SEND] Sending mapping request to AI ({len(required_fields)} fields)...")
        
        response = client.chat.completions.create(
            model=get_model(),
            messages=[
                {"role": "system", "content": "You are a strict data column matching expert. Only match columns that are exact or very close name variants. Never guess or match loosely. Return only valid JSON."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.1
        )
        
        print(f"      [RECV] Received response from AI")
        
        mapping = json.loads(response.choices[0].message.content)
        
        # Validate mapping
        valid_mappings = {}
        for required_field, actual_col in mapping.items():
            if actual_col and actual_col in actual_columns:
                valid_mappings[required_field] = actual_col
            else:
                valid_mappings[required_field] = None
        
        # Count successful mappings
        mapped_count = sum(1 for v in valid_mappings.values() if v is not None)
        print(f"      [OK] AI successfully mapped {mapped_count}/{len(required_fields)} fields")
        
        # Show some example mappings for debugging
        if mapped_count > 0:
            print(f"      [INFO] Sample mappings:")
            count = 0
            for req, actual in valid_mappings.items():
                if actual and count < 5:
                    print(f"         • {req} → {actual}")
                    count += 1
        
        return valid_mappings
        
    except Exception as e:
        print(f"      [ERROR] AI mapping failed: {str(e)}")
        import traceback
        traceback.print_exc()

def _column_profile(df, max_samples=6):
    """Generate rich column profiles for AI analysis.

    For each column we report:
      - pandas dtype, null %, unique count
      - For numeric: min / max / mean
      - For text: avg length, max length
      - Diverse sample values (spread across the unique-value range)
    """
    import numpy as np
    lines = []
    for col in df.columns:
        series = df[col]
        n = len(series)
        n_null = int(series.isna().sum())
        non_null = series.dropna()
        n_unique = int(non_null.nunique()) if len(non_null) > 0 else 0
        null_pct = round(n_null / n * 100) if n > 0 else 0

        # Diverse sampling: pick evenly spaced values from uniques
        uniques = non_null.unique()
        if len(uniques) > max_samples:
            idx = np.linspace(0, len(uniques) - 1, max_samples, dtype=int)
            samples = [str(uniques[i])[:80] for i in idx]
        else:
            samples = [str(v)[:80] for v in uniques[:max_samples]]

        extras = ""
        # Numeric stats
        if pd.api.types.is_numeric_dtype(series):
            try:
                extras = f" | min: {non_null.min()} | max: {non_null.max()} | mean: {round(float(non_null.mean()), 2)}"
            except Exception:
                pass
        # Text stats
        elif pd.api.types.is_string_dtype(series) or series.dtype == object:
            try:
                lengths = non_null.astype(str).str.len()
                if len(lengths) > 0:
                    extras = f" | avg_len: {round(float(lengths.mean()))} | max_len: {int(lengths.max())}"
            except Exception:
                pass

        lines.append(
            f"  * {col} | dtype: {series.dtype} | nulls: {null_pct}% | unique: {n_unique}{extras} | samples: {samples}"
        )
    return "\n".join(lines)


_STANDARD_HEADERS_LOWER = {h.lower().strip() for h in DEFAULT_STANDARD_HEADERS}

_DATE_PATTERNS = re.compile(
    r'\d{4}[-/]\d{1,2}[-/]\d{1,2}'  # 2024-01-15
    r'|\d{1,2}[-/]\d{1,2}[-/]\d{2,4}'  # 15/01/2024
    r'|\d{1,2}\s+(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\s+\d{2,4}'
    r'|(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\w*\s+\d{1,2}'
    , re.IGNORECASE
)

_PAY_TERM_PATTERNS = re.compile(
    r'\bNet\s*\d+'
    r'|N\d{2,3}\b'
    r'|D\d{2,3}\b'
    r'|\d+%\s*\d+'
    r'|\bCOD\b'
    r'|\bDUE\b'
    r'|\bPrepaid\b'
    r'|\bImmediate\b'
    , re.IGNORECASE
)

_SUPPLIER_SUFFIXES = re.compile(
    r'\b(Inc|Corp|Ltd|LLC|LLP|GmbH|S\.?A\.?|Pty|PLC|Co\.?|Group|Holdings|International|Intl)\b',
    re.IGNORECASE
)

_COUNTRY_PATTERN = re.compile(
    r'^(US|USA|UK|DE|FR|CN|JP|IN|AU|CA|BR|MX|IT|ES|NL|SE|CH|KR|SG|TH|MY|PH|ID|VN|TW|HK|'
    r'Germany|France|China|Japan|India|Australia|Canada|Brazil|Mexico|Italy|Spain|Netherlands|'
    r'Sweden|Switzerland|United States|United Kingdom|South Korea|Singapore|Thailand|Malaysia|'
    r'Philippines|Indonesia|Vietnam|Taiwan|Hong Kong)$',
    re.IGNORECASE
)


def _deterministic_checks(sheet_key, df, column_names):
    """Fast rule-based checks that don't need AI. Returns a set of action names."""
    actions = set()

    col_names_lower = {str(c).lower().strip() for c in column_names}

    # ── Map Headers: if ANY column doesn't match a standard header ──
    non_standard = col_names_lower - _STANDARD_HEADERS_LOWER
    # Ignore generic unnamed/index cols
    meaningful_non_std = {c for c in non_standard
                         if not c.startswith('unnamed') and not c.startswith('column_')}
    if meaningful_non_std:
        actions.add('Map Headers')

    # ── Add Record ID: no RECORD_ID-like column ──
    has_record_id = any('record' in c and 'id' in c for c in col_names_lower)
    if not has_record_id:
        actions.add('Add Record ID')

    # Sample up to 200 non-null values per column for pattern checks
    for col in column_names:
        try:
            vals = df[col].dropna()
            if len(vals) == 0:
                continue
            sample = vals.sample(min(200, len(vals)), random_state=42).astype(str)
        except Exception:
            continue

        col_lower = str(col).lower()

        # ── Fix Dates: mixed date-like strings ──
        if 'date' in col_lower or 'dt' in col_lower or sample.apply(lambda v: bool(_DATE_PATTERNS.search(str(v)))).mean() > 0.3:
            dtypes_mixed = sample.apply(lambda v: type(v).__name__).nunique() > 1
            formats_mixed = sample.apply(lambda v: bool(_DATE_PATTERNS.search(str(v)))).mean() > 0.2
            if dtypes_mixed or formats_mixed:
                actions.add('Fix Dates')

        # ── Fix Payment Terms ──
        if 'payment' in col_lower or 'term' in col_lower or 'pay' in col_lower:
            if sample.apply(lambda v: bool(_PAY_TERM_PATTERNS.search(str(v)))).mean() > 0.1:
                actions.add('Fix Payment Terms')

        # ── Fix Supplier Names ──
        if any(kw in col_lower for kw in ('supplier', 'vendor', 'vend', 'supp')):
            if sample.apply(lambda v: bool(_SUPPLIER_SUFFIXES.search(str(v)))).mean() > 0.15:
                actions.add('Fix Supplier Names')

        # ── Fix Supplier Country ──
        if any(kw in col_lower for kw in ('country', 'ctry', 'nation')):
            if sample.apply(lambda v: bool(_COUNTRY_PATTERN.match(str(v).strip()))).mean() > 0.3:
                actions.add('Fix Supplier Country')

        # ── Fix Regions ──
        if any(kw in col_lower for kw in ('region', 'geo', 'area')):
            actions.add('Fix Regions')

        # ── Fix Plant/Site Names ──
        if any(kw in col_lower for kw in ('plant', 'site', 'location', 'facility')):
            actions.add('Fix Plant/Site Names')

    # Always recommend quality check
    actions.add('Check Quality')

    return actions


def _build_profiles_in_batches(df, batch_size=80):
    """For wide sheets, profile columns in chunks and concatenate."""
    cols = list(df.columns)
    if len(cols) <= batch_size:
        return _column_profile(df)

    parts = []
    for i in range(0, len(cols), batch_size):
        batch_cols = cols[i:i + batch_size]
        parts.append(_column_profile(df[batch_cols]))
    return "\n".join(parts)


def analyze_single_sheet_batch(batch_data, tools_context, std_headers_text, api_key):
    """
    Analyze a batch of sheets using column profiles.
    Returns: (analysis_dict, error_message)
    """
    try:
        client = get_client(api_key)

        sheets_text = ""
        for key, info in batch_data.items():
            sheets_text += f"\n{'='*60}\nSHEET: {key}\n"
            sheets_text += f"Size: ~{info['rows']} rows x {info['cols']} columns\n"
            sheets_text += f"Column Profiles:\n{info['profiles']}\n"

        prompt = f"""You are a Data Quality Expert analyzing procurement/spend data sheets.

{tools_context}

STANDARD HEADERS (the canonical column names that well-formatted data should use):
{std_headers_text}

{sheets_text}

For EACH sheet return:

1. "data_type": ONE of: "Invoice/Transaction", "Purchase Order", "Supplier Master",
   "Contract", "Material Master", "Aggregated Summary", "Mixed"

2. "summary": 1-2 sentence business description. Mention key data attributes and quality.

3. "actions": Recommended operations. Use ONLY the exact operation names from the list above.
   DECISION RULES -- use column PROFILES (samples, types, stats), not just names:

   "Map Headers"
     -> Suggest if ANY column name does not exactly match (case-insensitive) a standard header.
        Even 1 non-standard name means the sheet needs mapping.
        Examples of non-standard: "Vend_Name", "Invoice Dt", "amt_usd", "col1", "FY3_LOCAL"

   "Fix Dates"
     -> Columns with date-like samples in MIXED formats, or date columns stored as strings/objects.
        Look for samples like "2024-01-15", "15/01/2024", "Jan 2024" in the SAME column.

   "Fix Payment Terms"
     -> Samples containing payment-term patterns: "Net 30", "N45", "2%10 Net 30", "COD", "D30",
        or columns named payment/terms/pay with such values.

   "Fix Supplier Country"
     -> Country abbreviations (US, DE, CN, UK) or full country names in a country/ctry column,
        OR inconsistent mix of abbreviations and full names.

   "Fix Supplier Names"
     -> Supplier/vendor columns with corporate suffixes (Inc, Ltd, LLC, Corp, GmbH, SA, PLC).
        These need normalization to remove noise.

   "Fix Regions"
     -> Columns with region/geo data that could be standardized to APAC/EMEA/NA/LATAM.

   "Fix Plant/Site Names"
     -> Plant/site/location/facility columns with codes or inconsistent naming.

   "Add Record ID"
     -> No column named RECORD_ID or similar sequential identifier exists.

   "Check Quality"
     -> ALWAYS include. Every sheet benefits from completeness analysis.

   PRIORITY: List most impactful actions first. Include ALL that apply.

CRITICAL: Use the EXACT sheet key from the input as the JSON key. Do NOT rename or modify keys.

Return JSON:
{{
  "exact_sheet_key": {{
    "data_type": "...",
    "summary": "...",
    "actions": ["Action 1", "Action 2", ...]
  }}
}}"""

        response = client.chat.completions.create(
            model=get_model(),
            messages=[
                {"role": "system", "content": "Output JSON only. Be thorough -- recommend every applicable action. Err on the side of suggesting 'Map Headers' if columns aren't perfectly standard."},
                {"role": "user", "content": prompt}
            ],
            response_format={"type": "json_object"},
            temperature=0.1
        )

        batch_result = json.loads(response.choices[0].message.content)
        return batch_result, None

    except Exception as e:
        err_msg = str(e).strip() or "Connection error"
        safe_summary = f"AI analysis unavailable ({err_msg}). Deterministic checks applied."
        error_result = {
            k: {
                "data_type": "Unknown",
                "summary": safe_summary,
                "actions": []
            }
            for k in batch_data.keys()
        }
        return error_result, str(e)


def analyze_sheets_agent(files_info, api_key):
    """
    Analyse all sheets using:
      1. Rich column profiles (dtype, nulls, unique counts, numeric range, text length, diverse samples)
      2. Deterministic rule-based pre-checks (header matching, pattern detection)
      3. AI classification for data type, summary, and additional actions
      4. Concurrent batch processing for speed
    """
    print("\n=== SHEET ANALYSIS START ===")

    tools_context = """AVAILABLE OPERATIONS (use these EXACT names):
1. 'Map Headers' - Rename columns to standard header names
2. 'Fix Dates' - Standardize mixed date formats
3. 'Fix Payment Terms' - Parse payment terms (Net 30, N45, COD, etc.)
4. 'Fix Supplier Country' - Standardize country names/codes
5. 'Fix Regions' - Map to APAC, EMEA, NA, LATAM
6. 'Fix Supplier Names' - Remove corporate suffixes (Inc, Ltd, LLC)
7. 'Fix Plant/Site Names' - Standardize plant/location names
8. 'Check Quality' - Data quality and completeness analysis
9. 'Add Record ID' - Add unique sequential identifier"""

    std_headers_text = "\n".join(f"  - {h}" for h in DEFAULT_STANDARD_HEADERS)

    sheet_metadata = {}   # key -> {rows, cols, profiles, column_names}
    sheet_dfs = {}        # key -> DataFrame (for deterministic checks)
    total_sheets = 0

    for filename, file_info in files_info.items():
        filepath = file_info['path']
        file_type = file_info.get('type', 'excel')

        for si in file_info['sheets']:
            sheet_name = si['name']
            sheet_key = f"{filename}::{sheet_name}"
            total_sheets += 1

            try:
                if file_type == 'csv':
                    df = pd.read_csv(filepath, nrows=500)
                else:
                    df = pd.read_excel(filepath, sheet_name=sheet_name, nrows=500, engine='openpyxl')

                profiles = _build_profiles_in_batches(df)
                sheet_metadata[sheet_key] = {
                    'rows': si.get('rows', len(df)),
                    'cols': len(df.columns),
                    'profiles': profiles,
                    'column_names': list(df.columns),
                }
                sheet_dfs[sheet_key] = df
                print(f"  [OK] Profiled: {sheet_key} ({len(df.columns)} cols)")
            except Exception as e:
                sheet_metadata[sheet_key] = {
                    'rows': si.get('rows', 0), 'cols': 0,
                    'profiles': 'Empty or unreadable',
                    'column_names': [],
                }
                print(f"  [WARN] Could not profile: {sheet_key} - {e}")

    # ── Phase 1: deterministic checks (instant, no API call) ──
    deterministic_actions = {}
    for sk, meta in sheet_metadata.items():
        df = sheet_dfs.get(sk)
        if df is not None and len(meta['column_names']) > 0:
            deterministic_actions[sk] = _deterministic_checks(sk, df, meta['column_names'])
        else:
            deterministic_actions[sk] = {'Check Quality'}
    print(f"  Deterministic checks done for {len(deterministic_actions)} sheets")

    # ── Phase 2: AI analysis (concurrent batches) ──
    print(f"Total sheets to analyze: {total_sheets}")

    batch_size = 3
    sheet_keys = list(sheet_metadata.keys())
    batches = [sheet_keys[i:i + batch_size] for i in range(0, len(sheet_keys), batch_size)]
    max_workers = min(4, max(1, len(batches)))

    print(f"Processing {len(batches)} AI batches ({max_workers} workers)...")

    final_analysis = {}

    from concurrent.futures import ThreadPoolExecutor, as_completed, TimeoutError

    try:
        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            future_to_batch = {
                executor.submit(
                    analyze_single_sheet_batch,
                    {k: sheet_metadata[k] for k in batch_keys},
                    tools_context,
                    std_headers_text,
                    api_key
                ): batch_keys
                for batch_keys in batches
            }

            for future in as_completed(future_to_batch, timeout=120):
                try:
                    batch_result, error = future.result(timeout=90)
                    final_analysis.update(batch_result)
                    if error:
                        print(f"  [WARN] Batch warning: {error}")
                except TimeoutError:
                    print(f"  [WARN] Batch timeout - skipping")
                except Exception as e:
                    print(f"  [WARN] Batch error: {e}")

    except TimeoutError:
        print(f"  [WARN] Overall timeout - returning partial results")
    except Exception as e:
        print(f"  [WARN] Executor error: {e}")
        import traceback
        traceback.print_exc()

    # ── Phase 3: merge deterministic + AI actions (deterministic wins if AI missed them) ──
    for sk in sheet_keys:
        det = deterministic_actions.get(sk, set())
        if sk in final_analysis:
            ai_actions = set(final_analysis[sk].get('actions', []))
            merged = list(det | ai_actions)
            # Sort: Map Headers first, Check Quality last, rest alphabetical
            priority = {'Map Headers': 0, 'Check Quality': 99}
            merged.sort(key=lambda a: (priority.get(a, 50), a))
            final_analysis[sk]['actions'] = merged
        else:
            final_analysis[sk] = {
                'data_type': 'Unknown',
                'summary': 'AI analysis unavailable. Deterministic checks applied.',
                'actions': sorted(det)
            }

    print(f"=== ANALYSIS COMPLETE: {len(final_analysis)} sheets analyzed ===\n")

    return final_analysis


def process_all_sheets(dfs_dict, agent_func, agent_name, api_key=None, progress_callback=None, **agent_kwargs):
    """
    Apply an agent function to all sheets in a dictionary.
    Handles both old 2-tuple (df, msg) and new 3-tuple (df, msg, cost) returns.
    Returns:
        tuple: (updated_dfs_dict, results_list, errors_list)
              The last result may include a 'cost' key in results if agents return cost data.
    """
    import time as _time
    total = len(dfs_dict)
    results = []
    errors = []
    updated_dfs = {}
    all_costs = []
    start = _time.time()
    
    print(f"\n=== {agent_name} - Processing {total} sheets ===")
    
    for idx, (sheet_name, df) in enumerate(dfs_dict.items(), 1):
        print(f"\n  [{idx}/{total}] Processing: {sheet_name}")
        print(f"    Input: {len(df)} rows × {len(df.columns)} columns")
        
        if progress_callback:
            elapsed = _time.time() - start
            eta = (elapsed / idx) * (total - idx) if idx > 0 else None
            progress_callback(idx, total, f"Processing {sheet_name}...", eta)
        
        try:
            result = agent_func(df, api_key, **agent_kwargs)

            if isinstance(result, tuple) and len(result) >= 3:
                modified_df, message, cost_data = result[0], result[1], result[2]
                if isinstance(cost_data, dict):
                    all_costs.append(cost_data)
            elif isinstance(result, tuple) and len(result) == 2:
                modified_df, message = result
            else:
                modified_df, message = df, str(result)
            
            cols_before = set(df.columns)
            cols_after = set(modified_df.columns)
            new_cols = cols_after - cols_before
            
            if new_cols:
                print(f"    Output: {len(modified_df)} rows × {len(modified_df.columns)} columns")
                print(f"    [OK] NEW COLUMNS ADDED: {list(new_cols)}")
            else:
                print(f"    Output: No changes (same columns)")
            
            updated_dfs[sheet_name] = modified_df
            results.append(f"{sheet_name}: {message}")
            print(f"    Message: {message}")
            
        except Exception as e:
            updated_dfs[sheet_name] = df
            errors.append(f"{sheet_name}: {str(e)}")
            print(f"    [ERROR] ERROR: {str(e)}")
            import traceback
            traceback.print_exc()
    
    print(f"\n=== {agent_name} Complete ===")
    print(f"  Success: {len(results)}, Errors: {len(errors)}\n")

    if all_costs:
        agg = {
            'prompt_tokens': sum(c.get('prompt_tokens', 0) for c in all_costs),
            'completion_tokens': sum(c.get('completion_tokens', 0) for c in all_costs),
            'total_tokens': sum(c.get('total_tokens', 0) for c in all_costs),
            'api_calls': sum(c.get('api_calls', 0) for c in all_costs),
            'cost_usd': round(sum(c.get('cost_usd', 0) for c in all_costs), 6),
            'elapsed_seconds': round(_time.time() - start, 1),
            'errors': [e for c in all_costs for e in c.get('errors', [])],
        }
        results.append(f"__cost__:{json.dumps(agg)}")

    return updated_dfs, results, errors


def map_headers_for_sheet(sheet_name, df, standard_headers, api_key):
    """
    Map headers for a single sheet using INTELLIGENT BATCHING
    
    For datasets with >50 columns, splits into batches of 50 columns each
    and processes each batch separately with confidence scoring
    
    Returns: (sheet_name, mapping_df, mapping_dict, error)
    """
    try:
        print(f"\n  [DATA] Sheet '{sheet_name}': Starting header mapping...")
        
        client = get_client(api_key)
        print(f"  [OK] OpenAI client initialized")
        
        total_columns = len(df.columns)
        print(f"  [DATA] Sheet '{sheet_name}': {total_columns} columns")
        
        # BATCHING THRESHOLD
        BATCH_SIZE = 50
        
        # Create standard headers list with definitions (used in all batches)
        print(f"  [FIX] Building standard headers list ({len(standard_headers)} headers)...")
        standard_headers_with_defs = []
        for h in standard_headers:
            if h in HEADER_DEFINITIONS:
                standard_headers_with_defs.append(f"- {h}: {HEADER_DEFINITIONS[h]}")
            else:
                standard_headers_with_defs.append(f"- {h}")
        
        standard_headers_text = "\n".join(standard_headers_with_defs)
        print(f"  [OK] Standard headers prepared")
        
        # Track best mappings: {original_column: (standard_header, confidence)}
        best_mappings = {}
        
        if total_columns > BATCH_SIZE:
            # BATCH MODE
            print(f"  [SYNC] BATCH mode: Splitting into batches of {BATCH_SIZE}")
            
            all_columns = list(df.columns)
            num_batches = (total_columns + BATCH_SIZE - 1) // BATCH_SIZE
            
            for batch_idx in range(num_batches):
                start_idx = batch_idx * BATCH_SIZE
                end_idx = min(start_idx + BATCH_SIZE, total_columns)
                batch_columns = all_columns[start_idx:end_idx]
                
                print(f"  [BATCH] Batch {batch_idx + 1}/{num_batches}: Columns {start_idx + 1}-{end_idx} ({len(batch_columns)} columns)")
                
                # Get context for this batch
                batch_context = {}
                for col in batch_columns:
                    try:
                        valid_samples = [str(x) for x in df[col].dropna().head(10).tolist()]
                        batch_context[str(col)] = valid_samples
                    except Exception:
                        continue
                
                # Show current best mappings to avoid duplicates
                current_mappings_text = ""
                if best_mappings:
                    current_mappings_text = "\n--- CURRENT BEST MAPPINGS (from previous batches) ---\n"
                    for orig_col, (std_h, score) in sorted(best_mappings.items(), key=lambda x: x[1][1], reverse=True)[:10]:
                        current_mappings_text += f"- {std_h} ← {orig_col} (confidence: {score})\n"
                    if len(best_mappings) > 10:
                        current_mappings_text += f"... and {len(best_mappings) - 10} more mappings\n"
                
                prompt = f"""
                Map columns for Sheet: '{sheet_name}' - Batch {batch_idx + 1}/{num_batches}.
                
                --- ALL STANDARD HEADERS (with definitions) ---
                {standard_headers_text}
                
                {current_mappings_text}
                
                --- CLIENT COLUMNS IN THIS BATCH (with sample data) ---
                {json.dumps(batch_context, indent=2)}
            
                --- RULES ---
                1. Return JSON with TWO keys:
                   {{"mappings": {{"Client Column": "Standard Header"}}, "confidence": {{"Client Column": score_0_to_100}}}}
                
                2. Confidence scoring:
                   - 100 = Exact match (identical names)
                   - 85-99 = Very strong semantic match with data validation
                   - 70-84 = Good match based on name and sample data
                   - 50-69 = Reasonable match
                   - 0-49 = Weak/uncertain match
                
                3. Use definitions to understand what each standard header means
                4. Validate with sample data (dates should contain dates, amounts should be numeric, etc.)
                5. If you find a column that could replace a current mapping with HIGHER confidence, include it
                6. Semantic matches: "Vend Name"→"SUPPLIER NAME_N", "PO#"→"PURCHASEORDER", "Inv Date"→"INVOICE DATE"
                7. ONLY map columns you're reasonably confident about
                
                Example output:
                {{
                    "mappings": {{
                        "INVOICE_DATE_COL": "INVOICE DATE",
                        "VENDOR_NAME": "SUPPLIER NAME_N"
                    }},
                    "confidence": {{
                        "INVOICE_DATE_COL": 90,
                        "VENDOR_NAME": 95
                    }}
                }}
                """
                
                try:
                    response = client.chat.completions.create(
                        model=get_model(),
                        messages=[
                            {"role": "system", "content": "You are an expert Data Mapper. Provide confidence scores for all mappings. Output JSON only."},
                            {"role": "user", "content": prompt}
                        ],
                        response_format={"type": "json_object"}
                    )
                    
                    ai_response = response.choices[0].message.content
                    print(f"    [AI] AI Response: {ai_response[:150]}...")
                    
                    batch_result = json.loads(ai_response)
                    batch_mappings = batch_result.get("mappings", {})
                    batch_confidence = batch_result.get("confidence", {})
                    
                    print(f"    [OK] Found {len(batch_mappings)} mappings in this batch")
                    
                    # Update best mappings
                    for orig_col, std_header in batch_mappings.items():
                        if orig_col not in df.columns:
                            continue
                        
                        confidence = batch_confidence.get(orig_col, 50)
                        
                        # Check if this original column has a better mapping
                        if orig_col in best_mappings:
                            old_std, old_conf = best_mappings[orig_col]
                            if confidence > old_conf:
                                print(f"    [SYNC] Better mapping for '{orig_col}': '{std_header}' (conf: {confidence}) replaces '{old_std}' (conf: {old_conf})")
                                best_mappings[orig_col] = (std_header, confidence)
                        else:
                            best_mappings[orig_col] = (std_header, confidence)
                            print(f"    [OK] '{orig_col}' → '{std_header}' (confidence: {confidence})")
                
                except Exception as batch_error:
                    print(f"    [WARN] Batch {batch_idx + 1} error: {batch_error}")
                    continue
            
            # Convert to final format
            valid_mapping = {orig_col: std_header for orig_col, (std_header, conf) in best_mappings.items()}
            print(f"  [OK] BATCH mode complete: {len(valid_mapping)} total mappings")
            
        else:
            # SINGLE BATCH MODE (≤50 columns) - Original logic
            print(f"  [BATCH] SINGLE batch mode: {total_columns} columns")
            print(f"  [FIX] Building column context with sample data...")
            
            columns_context = {}
            for col in df.columns:
                try:
                    valid_samples = [str(x) for x in df[col].dropna().head(10).tolist()]
                    columns_context[str(col)] = valid_samples
                except Exception:
                    continue
            
            prompt = f"""
            Map columns for Sheet: '{sheet_name}'.
            
            --- STANDARD HEADERS (with definitions) ---
            {standard_headers_text}
            
            --- CLIENT COLUMNS (with sample data) ---
            {json.dumps(columns_context, indent=2)}
        
            --- CRITICAL MAPPING RULES ---
            
            [WARN] IMPORTANT: Column NAMES can be MESSY, MISLEADING, or ABBREVIATED!
            You MUST analyze the ACTUAL DATA VALUES to determine what each column truly contains.
            
            1. **Analyze Data Values First, Names Second**:
               - If values look like dates (2024-01-15, Jan 2024) → DATE field
               - If values are company names (Acme Corp, XYZ Industries) → SUPPLIER NAME
               - If values are countries (USA, Germany, China) → COUNTRY field
               - If values are numbers (1000.50, 25000.00) → AMOUNT/SPEND field
               - If values are product descriptions → MATERIAL DESCRIPTION
               - If values are codes (PO-12345, INV-98765) → PURCHASEORDER or INVOICE NO
            
            2. **Ignore Misleading Column Names**:
               - Column "FY3_LOCAL" with date values → Map to date field
               - Column "MISC" with supplier names → Map to SUPPLIER NAME
               - Column "COL_123" with amounts → Map to SPEND field
            
            3. **Pattern Recognition**:
               - Date patterns: YYYY-MM-DD, DD/MM/YYYY, timestamps
               - Amount patterns: Numeric with decimals
               - Text patterns: Multi-word descriptions
               - Code patterns: Alphanumeric IDs
            
            4. **Smart Matching Examples**:
               - "WEIRD_COL" with ["Acme Corp", "XYZ Ltd"] → "SUPPLIER NAME_N"
               - "FLD_23" with ["2024-01-15", "2024-02-20"] → "INVOICE DATE"
               - "X_123" with ["USA", "Germany"] → "SUPPLIER COUNTRY_N"
            
            5. Return JSON: {{ "Client Column Name": "Standard Header Name" }}
            6. Use definitions to understand what data each standard header should contain
            7. Map variations: "Vend Name"→"SUPPLIER NAME_N", "PO#"→"PURCHASEORDER"
            8. Only map columns you're confident about based on their DATA CONTENT
            
            [TARGET] GOAL: Map based on WHAT THE DATA ACTUALLY CONTAINS!
            """
            
            print(f"  [GO] Calling OpenAI API for mapping...")
            response = client.chat.completions.create(
                model=get_model(),
                messages=[
                    {"role": "system", "content": "You are an expert Data Mapper. Use the definitions to make accurate semantic mappings. Output JSON only."},
                    {"role": "user", "content": prompt}
                ],
                response_format={"type": "json_object"}
            )
            
            ai_response = response.choices[0].message.content
            print(f"  [AI] AI Response: {ai_response[:200]}...")
            
            mapping_dict = json.loads(ai_response)
            print(f"  [INFO] AI returned {len(mapping_dict)} mappings")
            
            valid_mapping = {k: v for k, v in mapping_dict.items() if k in df.columns}
            print(f"  [OK] Valid mappings (columns exist in dataframe): {len(valid_mapping)}")
        
        # Add exact matches that AI might have missed
        standard_headers_set = set(standard_headers)
        standard_headers_lower = {h.lower(): h for h in standard_headers}
        
        for col in df.columns:
            col_str = str(col).strip()
            col_lower = col_str.lower()
            
            if col_str in standard_headers_set and col_str not in valid_mapping:
                valid_mapping[col_str] = col_str
            elif col_lower in standard_headers_lower and col_str not in valid_mapping:
                valid_mapping[col_str] = standard_headers_lower[col_lower]
        
        if valid_mapping:
            mapping_data = [
                {"Original Header": k, "Mapped Header": v}
                for k, v in valid_mapping.items()
            ]
            mapping_df = pd.DataFrame(mapping_data)
            print(f"  [OK] Final result: {len(valid_mapping)} mappings for '{sheet_name}'")
            return sheet_name, mapping_df, valid_mapping, None
        else:
            print(f"  [WARN] WARNING: No mappings found for '{sheet_name}'")
            print(f"      - Total columns in sheet: {len(df.columns)}")
            print(f"      - Columns: {list(df.columns)[:10]}...")
            return sheet_name, None, None, None
    
    except Exception as e:
        print(f"  [ERROR] ERROR in map_headers_for_sheet for '{sheet_name}': {type(e).__name__}: {str(e)}")
        import traceback
        traceback.print_exc()
        return sheet_name, None, None, str(e)



def map_headers_all_sheets(dfs_dict, standard_headers, api_key, progress_callback=None):
    """
    Map headers for all sheets in parallel
    Returns: (sheet_mappings, valid_mappings_dict, errors)
    """
    print(f"\n=== STARTING HEADER MAPPING ===")
    print(f"  Total sheets to process: {len(dfs_dict)}")
    print(f"  Standard headers count: {len(standard_headers)}")
    
    sheet_mappings = {}  # For display
    valid_mappings_dict = {}  # For application
    errors = []
    
    total = len(dfs_dict)
    completed = 0
    
    # Process sheets in parallel
    print(f"  [SYNC] Starting parallel processing...")
    with ThreadPoolExecutor(max_workers=min(5, total)) as executor:
        futures = {
            executor.submit(map_headers_for_sheet, name, df, standard_headers, api_key): name
            for name, df in dfs_dict.items()
        }
        
        for future in as_completed(futures):
            sheet_name, mapping_df, valid_mapping, error = future.result()
            completed += 1
            print(f"  [RECV] Received result for sheet {completed}/{total}")
            
            if progress_callback:
                progress_callback(completed, total, f"Processed {sheet_name}")
            
            if error:
                print(f"  [WARN] Sheet '{sheet_name}' had error: {error}")
                errors.append(f"Error mapping sheet '{sheet_name}': {error}")
            elif mapping_df is not None:
                print(f"  [OK] Sheet '{sheet_name}': {len(mapping_df)} mappings stored")
                sheet_mappings[sheet_name] = mapping_df
                valid_mappings_dict[sheet_name] = valid_mapping
            else:
                print(f"  [WARN] Sheet '{sheet_name}': No mappings found")
    
    print(f"\n=== HEADER MAPPING COMPLETE ===")
    print(f"  Successfully mapped sheets: {len(sheet_mappings)}/{total}")
    print(f"  Errors: {len(errors)}")
    
    return sheet_mappings, valid_mappings_dict, errors



def apply_header_mappings(dfs_dict, mappings_dict):
    """
    Apply header mappings to all sheets
    Returns: updated_dfs_dict
    """
    updated_dfs = {}
    for sheet_name, df in dfs_dict.items():
        if sheet_name in mappings_dict:
            mapping = mappings_dict[sheet_name]
            updated_dfs[sheet_name] = df.rename(columns=mapping)
        else:
            updated_dfs[sheet_name] = df
    
    return updated_dfs
