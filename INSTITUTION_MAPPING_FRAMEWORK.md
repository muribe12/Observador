# Institution Crosswalk Template & Mapping Framework

**Purpose:** Normalize and join CGR budget data to SICOP procurement data via institution identifier  
**Status:** Awaiting data source research completion

---

## Crosswalk Template Structure

### Main Crosswalk Table: `institution_mapping`

```sql
CREATE TABLE institution_mapping (
    -- Primary Key
    mapping_id              SERIAL PRIMARY KEY,
    
    -- Source identifiers (preserve original data)
    cgr_institution_id      VARCHAR(50),
    cgr_institution_name    VARCHAR(500),
    cgr_legal_id            VARCHAR(20),
    cgr_sector              VARCHAR(100),
    cgr_institution_type    VARCHAR(100),
    cgr_parent_institution  VARCHAR(500),
    
    sicop_entity_id         VARCHAR(50),
    sicop_entity_name       VARCHAR(500),
    sicop_legal_id          VARCHAR(20),
    sicop_buyer_id          VARCHAR(50),
    sicop_institution_type  VARCHAR(100),
    sicop_parent_entity     VARCHAR(500),
    
    -- Normalized / canonical values
    canonical_institution_name  VARCHAR(500),
    canonical_institution_key   VARCHAR(100),
    
    -- Matching metadata
    match_method            VARCHAR(50),     -- LEGAL_ID, OFFICIAL_ID, INSTITUTION_CODE, EXACT_NAME, NORMALIZED_NAME, MANUAL_REVIEW, UNMATCHED
    match_confidence        VARCHAR(20),     -- HIGH, MEDIUM, LOW
    relationship_type       VARCHAR(20),     -- ONE_TO_ONE, ONE_TO_MANY, MANY_TO_ONE, UNRESOLVED
    
    -- Validation
    validation_status       VARCHAR(50),     -- VERIFIED, UNVERIFIED, REQUIRES_REVIEW, MANUAL
    validation_notes        TEXT,
    
    -- Provenance
    source_cgr              VARCHAR(200),
    source_sicop            VARCHAR(200),
    mapping_date            DATE,
    mapping_reviewed_by     VARCHAR(100),
    
    -- Effective dating
    valid_from              DATE,
    valid_to                DATE,
    
    -- Audit
    created_at              TIMESTAMP DEFAULT NOW(),
    updated_at              TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

---

## Matching Rules (To Be Validated Against Real Data)

### Rule Priority Order

```
1. LEGAL_ID Match
   - Cédula jurídica from CGR = Cédula jurídica from SICOP
   - Confidence: HIGH (if both systems have this field)
   - Action: Automatic match

2. OFFICIAL_ID Match
   - Official government institution identifier
   - Confidence: HIGH (if verified as standard)
   - Action: Automatic match

3. INSTITUTION_CODE Match
   - Budget title code or other standardized code
   - Confidence: MEDIUM (verify uniqueness)
   - Action: Match with secondary verification

4. EXACT_NAME Match
   - Byte-for-byte identical institution name
   - Confidence: MEDIUM (verify no duplicates or name ambiguity)
   - Action: Match with secondary verification

5. NORMALIZED_NAME Match
   - After applying normalization rules
   - Confidence: LOW-MEDIUM (varies by name complexity)
   - Action: Manual review required

6. MANUAL_REVIEW
   - No automatic match possible
   - Confidence: PENDING
   - Action: Human analyst review

7. UNMATCHED
   - Institution appears in one source only
   - Confidence: N/A
   - Action: Flag for business stakeholder decision
```

---

## Normalized Name Algorithm

**Implementation (Python pseudocode):**

```python
def normalize_institution_name(raw_name: str) -> str:
    """
    Normalize institution name for fuzzy matching.
    Preserves organizational type distinctions.
    
    Examples:
        "Municipalidad de San José" → "MUNICIPALIDAD DE SAN JOSE"
        "Municipalidad de San José (San José)" → "MUNICIPALIDAD DE SAN JOSE"
        "Min. Hacienda" → Should NOT auto-match to "Ministerio de Hacienda" (requires lookup table)
        "MUNICIPALIDAD  DE  SAN  JOSE" → "MUNICIPALIDAD DE SAN JOSE" (whitespace normalization)
    """
    
    # Step 1: Trim leading/trailing whitespace
    name = raw_name.strip()
    
    # Step 2: Convert to uppercase
    name = name.upper()
    
    # Step 3: Remove diacritics (accents)
    # á→a, é→e, í→i, ó→o, ú→u, ñ→n
    import unicodedata
    name = ''.join(
        c for c in unicodedata.normalize('NFD', name)
        if unicodedata.category(c) != 'Mn'
    )
    
    # Step 4: Normalize whitespace (collapse multiple spaces to single space)
    name = ' '.join(name.split())
    
    # Step 5: Remove specific punctuation (keep hyphens, parentheses for now)
    # Remove: periods, commas, semicolons, colons, quotes
    punctuation_to_remove = r'[.,;:"\']'
    import re
    name = re.sub(punctuation_to_remove, '', name)
    
    # Step 6: Apply standardization mappings (OPTIONAL - only if lookup table exists)
    # Example: "MIN" → "MINISTERIO", "MUN" → "MUNICIPALIDAD"
    # ONLY apply if backed by official mapping table
    # standardization_map = load_official_abbreviations_map()
    # for abbrev, full_form in standardization_map.items():
    #     name = re.sub(r'\b' + re.escape(abbrev) + r'\b', full_form, name)
    
    # Step 7: Preserve organizational type distinctions
    # KEEP: MINISTERIO, MUNICIPALIDAD, INSTITUTO, CONSEJO, JUNTA, UNIVERSIDAD, BANCO, CAJA, PODER, TRIBUNAL
    # Example: "Consejo Nacional de Producción" should NOT match "Junta Nacional de Administración"
    
    return name
```

**Normalized Name Matching Logic:**

```python
def names_match_normalized(name1: str, name2: str, threshold: float = 0.95) -> bool:
    """
    Check if two institution names match after normalization.
    
    threshold: Minimum similarity score (0.0-1.0)
              0.95 = very strict (near-identical after normalization)
              0.85 = moderate (minor variations allowed)
              Do NOT use <0.85 without manual review
    """
    
    norm1 = normalize_institution_name(name1)
    norm2 = normalize_institution_name(name2)
    
    if norm1 == norm2:
        return True
    
    # Fuzzy matching (Levenshtein distance)
    # Use only for low-confidence matching
    import difflib
    similarity = difflib.SequenceMatcher(None, norm1, norm2).ratio()
    
    if similarity >= threshold:
        return True, similarity
    else:
        return False, similarity
```

---

## One-to-Many Relationship Handling

### Case 1: One CGR Institution → Multiple SICOP Buying Entities

**Example (Hypothetical):**
```
CGR: "Ministerio de Educación" (1 CGR record)
     ↓
SICOP: "Ministerio de Educación - Dirección Central" (buying entity)
       "Ministerio de Educación - Liceo A" (buying entity)
       "Ministerio de Educación - Liceo B" (buying entity)
       ... (multiple procurement units)
```

**Solution:**
- Mark relationship_type = "ONE_TO_MANY"
- Create separate mapping rows for each SICOP entity
- Link via canonical_institution_key
- Tag with "Parent institution" hierarchy

```
mapping_id | cgr_inst | sicop_entity      | relationship_type | hierarchy_level
1          | Min Ed   | Min Ed Central    | ONE_TO_MANY      | Parent
2          | Min Ed   | Min Ed Liceo A    | ONE_TO_MANY      | Child
3          | Min Ed   | Min Ed Liceo B    | ONE_TO_MANY      | Child
```

### Case 2: Multiple CGR Records → One SICOP Entity

**Example (Hypothetical):**
```
CGR: "Municipalidad de San José - Budget Line 1"
     "Municipalidad de San José - Budget Line 2"
     (Multiple CGR records for same institution)
     ↓
SICOP: "Municipalidad de San José" (1 single buying entity)
```

**Solution:**
- Consolidate on match
- Mark relationship_type = "MANY_TO_ONE"
- Document deduplicate rule

---

## Expected Matching Outcomes (To Be Filled in After Research)

### Matrix: Identifier Availability

| Identifier | CGR Has | SICOP Has | Recommended as Primary |
|---|---|---|---|
| Cédula jurídica | [PENDING] | [PENDING] | [PENDING] |
| Official Institution Code | [PENDING] | [PENDING] | [PENDING] |
| Budget Title Code | [PENDING] | [PENDING] | [PENDING] |
| Exact Institution Name | [PENDING] | [PENDING] | [PENDING] |
| Normalized Name | [PENDING] | [PENDING] | [PENDING] |

---

## Data Quality Checks

### Before Creating Crosswalk

```sql
-- 1. Check for duplicate names within each source
SELECT cgr_institution_name, COUNT(*) as count
FROM cgr_institutions
GROUP BY cgr_institution_name
HAVING COUNT(*) > 1;

-- 2. Check for NULL identifiers
SELECT COUNT(*) as missing_ids
FROM cgr_institutions
WHERE cgr_institution_id IS NULL OR cgr_institution_name IS NULL;

-- 3. Check SICOP entities without names
SELECT COUNT(*) as missing_names
FROM sicop_entities
WHERE sicop_entity_name IS NULL;

-- 4. Verify uniqueness of primary key candidate
SELECT cgr_legal_id, COUNT(*)
FROM cgr_institutions
WHERE cgr_legal_id IS NOT NULL
GROUP BY cgr_legal_id
HAVING COUNT(*) > 1;
```

### After Creating Crosswalk

```sql
-- 1. Verify referential integrity
SELECT COUNT(*) as unmatched_cgr
FROM cgr_institutions cgr
WHERE NOT EXISTS (
    SELECT 1 FROM institution_mapping m
    WHERE m.cgr_institution_id = cgr.cgr_institution_id
);

-- 2. Check for duplicate mappings
SELECT cgr_institution_id, sicop_entity_id, COUNT(*) as count
FROM institution_mapping
WHERE match_method != 'UNMATCHED'
GROUP BY cgr_institution_id, sicop_entity_id
HAVING COUNT(*) > 1;

-- 3. Report unverified mappings
SELECT COUNT(*) as unverified
FROM institution_mapping
WHERE validation_status = 'UNVERIFIED'
   OR validation_status = 'REQUIRES_REVIEW';
```

---

## Recommended Master Institution Table Design

Once mappings are validated, create canonical master:

```sql
CREATE TABLE dim_institution (
    institution_key         VARCHAR(20) PRIMARY KEY,
    legal_id                VARCHAR(20),
    official_institution_code VARCHAR(50),
    
    canonical_name          VARCHAR(500),
    canonical_acronym       VARCHAR(20),
    
    institution_type        VARCHAR(100),
    sector                  VARCHAR(100),
    subsector               VARCHAR(100),
    
    parent_institution_key  VARCHAR(20) REFERENCES dim_institution(institution_key),
    
    administrative_level    VARCHAR(50),
    geographic_scope        VARCHAR(100),
    
    active_from             DATE,
    active_to               DATE,
    
    created_at              TIMESTAMP,
    updated_at              TIMESTAMP
);

CREATE TABLE crosswalk_cgr (
    institution_key         VARCHAR(20),
    cgr_institution_id      VARCHAR(50),
    cgr_institution_name    VARCHAR(500),
    cgr_legal_id            VARCHAR(20),
    cgr_source              VARCHAR(200),
    valid_from              DATE,
    valid_to                DATE,
    PRIMARY KEY (institution_key, cgr_institution_id),
    FOREIGN KEY (institution_key) REFERENCES dim_institution(institution_key)
);

CREATE TABLE crosswalk_sicop (
    institution_key         VARCHAR(20),
    sicop_entity_id         VARCHAR(50),
    sicop_entity_name       VARCHAR(500),
    sicop_legal_id          VARCHAR(20),
    sicop_buyer_id          VARCHAR(50),
    sicop_source            VARCHAR(200),
    valid_from              DATE,
    valid_to                DATE,
    PRIMARY KEY (institution_key, sicop_entity_id),
    FOREIGN KEY (institution_key) REFERENCES dim_institution(institution_key)
);
```

This design allows:
- One-to-many mappings (1 dim_institution → many CGR records → many SICOP records)
- Temporal tracking (valid_from/valid_to for institutional changes)
- Hierarchical relationships (parent_institution_key)
- Full provenance (original CGR/SICOP IDs preserved)

---

## Next Steps

1. **Await research findings** on CGR and SICOP field inventories
2. **Validate candidate identifiers** against real data
3. **Create initial crosswalk** for three municipalities
4. **Test join logic** on budget + procurement queries
5. **Document matching rules** and exceptions
6. **Build master institution table** with dimensional model
7. **Implement data quality checks** as SQL validation rules

---

**Status:** Framework ready; awaiting research completion  
**Expected Completion:** Upon research agent findings

