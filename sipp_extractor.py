#!/usr/bin/env python3
"""
CGR-SIPP Data Extractor for Costa Rican Municipal Budget Data

Proof of Concept (PoC) implementation to:
1. Navigate CGR-SIPP system for three municipalities
2. Extract budget and execution data for fiscal year 2024
3. Validate data quality and completeness
4. Generate normalized output

Author: Data Engineering - Costa Rica Public Spending Transparency Project
Date: 2026-09-20
"""

import requests
from bs4 import BeautifulSoup
from datetime import datetime
import csv
import json
import sys
from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple
from urllib.parse import urlencode

# Configuration
SIPP_BASE_URL = "https://cgrweb.cgr.go.cr/apex/f"
SIPP_APP_ID = "150220"  # Main application
SIPP_DETAILED_APP_ID = "150210"  # Detailed reports

MUNICIPALITIES = {
    "San José": {"target_name": "Municipalidad de San José", "expected_code": None},
    "Montes de Oca": {"target_name": "Municipalidad de Montes de Oca", "expected_code": None},
    "Goicoechea": {"target_name": "Municipalidad de Goicoechea", "expected_code": None}
}

FISCAL_YEARS = [2024, 2023]

# SIPP Report Pages
SIPP_REPORTS = {
    "income_expense_by_institution": {
        "page": 2,
        "app": "150220",
        "name": "Ingresos y egresos por institución",
        "filters": ["P2_ANO", "P2_TIPO_INST", "P2_SUBTIPO_INST"]
    },
    "budget_documents": {
        "page": 11,
        "app": "150210",
        "name": "Documentos Presupuestarios",
        "filters": ["P11_ANO", "P11_INSTITUCION"]
    },
    "expenditure_by_account": {
        "page": 16,
        "app": "150210",
        "name": "Egresos por Cuenta",
        "filters": ["P16_ANO", "P16_INSTITUCION"]
    },
    "revenue_by_account": {
        "page": 15,
        "app": "150210",
        "name": "Ingresos por Cuenta",
        "filters": ["P15_ANO", "P15_INSTITUCION"]
    },
    "economic_classification_document": {
        "page": 26,
        "app": "150210",
        "name": "Clasificación Económica por Documento",
        "filters": ["P26_ANO", "P26_INSTITUCION"]
    },
    "planning_results": {
        "page": 20,
        "app": "150210",
        "name": "Resultados de Planes",
        "filters": ["P20_ANO", "P20_INSTITUCION"]
    }
}

@dataclass
class Institution:
    """Represents a Costa Rican public institution"""
    canonical_id: str
    source_name: str
    source_code: Optional[str] = None
    institution_type: str = "Municipality"
    valid_from: str = "2024-01-01"
    valid_to: Optional[str] = None
    
    def to_dict(self) -> Dict:
        return {
            "canonical_id": self.canonical_id,
            "source_name": self.source_name,
            "source_code": self.source_code,
            "institution_type": self.institution_type,
            "valid_from": self.valid_from,
            "valid_to": self.valid_to
        }

@dataclass
class BudgetFact:
    """Represents a budget or execution fact"""
    institution_id: str
    institution_name: str
    fiscal_year: int
    fiscal_month: Optional[int] = None
    budget_account_code: Optional[str] = None
    budget_account_name: Optional[str] = None
    stage: str = "PRESUPUESTADO"  # PRESUPUESTADO, EJECUTADO, GASTADO, etc.
    amount_crc: float = 0.0
    is_cumulative: bool = False
    data_source: str = "CGR-SIPP"
    source_url: str = ""
    retrieval_date: str = ""
    
    def to_dict(self) -> Dict:
        return {
            "institution_id": self.institution_id,
            "institution_name": self.institution_name,
            "fiscal_year": self.fiscal_year,
            "fiscal_month": self.fiscal_month,
            "budget_account_code": self.budget_account_code,
            "budget_account_name": self.budget_account_name,
            "stage": self.stage,
            "amount_crc": self.amount_crc,
            "is_cumulative": self.is_cumulative,
            "data_source": self.data_source,
            "source_url": self.source_url,
            "retrieval_date": self.retrieval_date
        }

class SIPPExtractor:
    """Main extractor for CGR-SIPP data"""
    
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "CGR-SIPP-PoC-Extractor/1.0 (Costa Rica Public Spending Transparency)"
        })
        self.retrieved_data = []
        self.extraction_log = []
        
    def log(self, message: str, level: str = "INFO"):
        """Log extraction messages"""
        timestamp = datetime.now().isoformat()
        log_entry = f"[{timestamp}] [{level}] {message}"
        self.extraction_log.append(log_entry)
        print(log_entry)
        
    def build_sipp_url(self, app_id: str, page: int, 
                       filters: Optional[Dict[str, str]] = None) -> str:
        """Build a SIPP page URL with optional filters"""
        params = {
            "p": f"{app_id}:{page}:::::"
        }
        
        url = f"{SIPP_BASE_URL}?{''.join([f'{k}={v}' for k, v in params.items()])}"
        
        if filters:
            filter_str = ",".join([f"{k},{v}" for k, v in filters.items()])
            url += f":{filter_str}"
        
        return url
    
    def fetch_sipp_page(self, app_id: str, page: int, 
                       filters: Optional[Dict[str, str]] = None) -> Optional[str]:
        """Fetch a SIPP page HTML"""
        url = self.build_sipp_url(app_id, page, filters)
        
        try:
            self.log(f"Fetching: {url}", "DEBUG")
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            self.log(f"✓ Retrieved page {page} from app {app_id}", "INFO")
            return response.text
        except requests.exceptions.RequestException as e:
            self.log(f"✗ Failed to fetch page {page}: {str(e)}", "ERROR")
            return None
    
    def extract_table_data(self, html: str) -> List[Dict[str, str]]:
        """Extract table data from SIPP HTML report"""
        try:
            soup = BeautifulSoup(html, "html.parser")
            
            # Find the main data table
            table = soup.find("table")
            if not table:
                self.log("No table found in HTML", "WARN")
                return []
            
            # Extract headers
            headers = []
            header_row = table.find("tr")
            if header_row:
                for th in header_row.find_all(["th", "td"]):
                    headers.append(th.get_text(strip=True))
            
            # Extract data rows
            data_rows = []
            for tr in table.find_all("tr")[1:]:  # Skip header row
                cells = [td.get_text(strip=True) for td in tr.find_all(["td", "th"])]
                if cells:
                    row_dict = dict(zip(headers, cells))
                    data_rows.append(row_dict)
            
            self.log(f"Extracted {len(data_rows)} rows from table", "INFO")
            return data_rows
        except Exception as e:
            self.log(f"Error extracting table data: {str(e)}", "ERROR")
            return []
    
    def discover_municipalities(self) -> List[Institution]:
        """Discover municipalities from SIPP system"""
        self.log("=== Phase 1: Discovering Municipalities ===", "INFO")
        
        institutions = []
        
        # Fetch the income/expense by institution page for 2024
        html = self.fetch_sipp_page("150220", 2, {"P2_ANO": "2024"})
        if not html:
            return institutions
        
        # Parse institution names
        soup = BeautifulSoup(html, "html.parser")
        
        # Look for option elements in selectors (simplified parsing)
        options = soup.find_all("option")
        municipality_names = []
        
        for option in options:
            text = option.get_text(strip=True)
            # Look for our target municipalities
            for key, config in MUNICIPALITIES.items():
                if key.lower() in text.lower():
                    municipality_names.append((config["target_name"], text))
                    self.log(f"✓ Found: {text}", "INFO")
        
        # Create Institution objects
        for display_name, sipp_name in municipality_names:
            inst_id = display_name.replace(" ", "_").lower()
            inst = Institution(
                canonical_id=inst_id,
                source_name=sipp_name,
                institution_type="Municipality"
            )
            institutions.append(inst)
        
        self.log(f"Discovered {len(institutions)} municipalities", "INFO")
        return institutions
    
    def extract_municipality_data(self, institution: Institution, 
                                 fiscal_year: int) -> Dict[str, List[BudgetFact]]:
        """Extract all budget data for a specific municipality and year"""
        self.log(f"\n=== Extracting: {institution.source_name} / {fiscal_year} ===", "INFO")
        
        results = {
            "budget_documents": [],
            "expenditure_by_account": [],
            "revenue_by_account": [],
            "economic_classification": [],
            "planning_results": []
        }
        
        # Extract from each report
        reports_to_extract = [
            ("expenditure_by_account", 16),
            ("revenue_by_account", 15),
            ("budget_documents", 11),
            ("economic_classification_document", 26),
            ("planning_results", 20)
        ]
        
        for report_key, page_num in reports_to_extract:
            self.log(f"  → Extracting {report_key} (page {page_num})", "INFO")
            
            filters = {
                f"P{page_num}_ANO": str(fiscal_year),
                f"P{page_num}_INSTITUCION": institution.source_name
            }
            
            html = self.fetch_sipp_page("150210", page_num, filters)
            if html:
                table_data = self.extract_table_data(html)
                
                # Convert table data to BudgetFact objects
                facts = self._convert_table_to_facts(
                    table_data, institution, fiscal_year, page_num
                )
                
                if facts:
                    results[report_key] = facts
                    self.log(f"    ✓ Extracted {len(facts)} records", "INFO")
                else:
                    self.log(f"    ⚠ No records extracted", "WARN")
        
        return results
    
    def _convert_table_to_facts(self, table_data: List[Dict], 
                               institution: Institution, 
                               fiscal_year: int,
                               page_num: int) -> List[BudgetFact]:
        """Convert SIPP table rows to normalized BudgetFact objects"""
        facts = []
        retrieval_date = datetime.now().isoformat().split("T")[0]
        
        for row in table_data:
            try:
                # Build fact based on report type
                fact = BudgetFact(
                    institution_id=institution.canonical_id,
                    institution_name=institution.source_name,
                    fiscal_year=fiscal_year,
                    retrieval_date=retrieval_date,
                    data_source="CGR-SIPP"
                )
                
                # Page-specific field mapping
                if page_num in [15, 16]:  # Revenue/Expenditure by account
                    fact.budget_account_code = row.get("Cuenta", "")
                    fact.budget_account_name = row.get("Descripción Cuenta", "")
                    
                    presupuestado_str = row.get("Presupuestado", "0")
                    ejecutado_str = row.get("Ejecutado", "0")
                    
                    # Parse amounts (handle decimal separators)
                    try:
                        fact.amount_crc = float(presupuestado_str.replace(",", "."))
                        fact.stage = "PRESUPUESTADO"
                        facts.append(fact)
                        
                        # Add execution as separate fact
                        fact_exec = BudgetFact(
                            institution_id=fact.institution_id,
                            institution_name=fact.institution_name,
                            fiscal_year=fact.fiscal_year,
                            fiscal_month=fact.fiscal_month,
                            budget_account_code=fact.budget_account_code,
                            budget_account_name=fact.budget_account_name,
                            stage="EJECUTADO",
                            amount_crc=float(ejecutado_str.replace(",", ".")),
                            is_cumulative=False,
                            data_source=fact.data_source,
                            source_url=fact.source_url,
                            retrieval_date=fact.retrieval_date
                        )
                        facts.append(fact_exec)
                    except ValueError:
                        self.log(f"  ⚠ Could not parse amounts for account {fact.budget_account_code}", "WARN")
                
                elif page_num == 11:  # Budget documents
                    # Document extraction logic
                    fact.budget_account_code = row.get("Documento", "")
                    fact.budget_account_name = row.get("Estado", "")
                    facts.append(fact)
                
                elif page_num == 26:  # Economic classification
                    fact.budget_account_code = row.get("Subpartida C.E.", "")
                    fact.budget_account_name = row.get("Monto C.E.", "")
                    facts.append(fact)
                
                elif page_num == 20:  # Planning results
                    fact.budget_account_code = row.get("Programa", "")
                    fact.budget_account_name = row.get("Objetivo", "")
                    facts.append(fact)
            
            except Exception as e:
                self.log(f"  ✗ Error converting row to fact: {str(e)}", "ERROR")
                continue
        
        return facts
    
    def validate_extraction(self, results: Dict) -> Dict[str, any]:
        """Validate extracted data for quality and completeness"""
        self.log("\n=== Data Quality Validation ===", "INFO")
        
        validation_results = {
            "total_records": 0,
            "by_report": {},
            "checks": {
                "execution_within_budget": None,
                "totals_consistent": None,
                "no_negative_values": None,
                "no_duplicates": None
            }
        }
        
        for report_key, facts in results.items():
            validation_results["by_report"][report_key] = len(facts)
            validation_results["total_records"] += len(facts)
        
        # Check for execution exceeding budget
        presupuestado_by_account = {}
        ejecutado_by_account = {}
        
        for report_key, facts in results.items():
            for fact in facts:
                key = f"{fact.institution_id}_{fact.fiscal_year}_{fact.budget_account_code}"
                
                if fact.stage == "PRESUPUESTADO":
                    presupuestado_by_account[key] = fact.amount_crc
                elif fact.stage == "EJECUTADO":
                    ejecutado_by_account[key] = fact.amount_crc
        
        execution_exceeds = 0
        for key in ejecutado_by_account:
            if key in presupuestado_by_account:
                if ejecutado_by_account[key] > presupuestado_by_account[key]:
                    execution_exceeds += 1
        
        if execution_exceeds == 0:
            validation_results["checks"]["execution_within_budget"] = "PASS"
            self.log("✓ All executions within budget", "INFO")
        else:
            validation_results["checks"]["execution_within_budget"] = f"WARNING: {execution_exceeds} accounts exceed budget"
            self.log(f"⚠ {execution_exceeds} accounts have execution > budget", "WARN")
        
        self.log(f"Total records validated: {validation_results['total_records']}", "INFO")
        
        return validation_results
    
    def export_results(self, results: Dict, institutions: List[Institution], 
                      output_dir: str = "."):
        """Export normalized data to CSV files"""
        self.log(f"\n=== Exporting Results ===", "INFO")
        
        # Export institutions
        institutions_file = f"{output_dir}/cgr_institutions_poc.csv"
        with open(institutions_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=[
                "canonical_id", "source_name", "source_code", 
                "institution_type", "valid_from", "valid_to"
            ])
            writer.writeheader()
            for inst in institutions:
                writer.writerow(inst.to_dict())
        self.log(f"✓ Institutions exported: {institutions_file}", "INFO")
        
        # Export all facts
        all_facts = []
        for report_results in results.values():
            for _, facts in report_results.items():
                all_facts.extend(facts)
        
        if all_facts:
            facts_file = f"{output_dir}/cgr_budget_facts_poc.csv"
            with open(facts_file, "w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=[
                    "institution_id", "institution_name", "fiscal_year", "fiscal_month",
                    "budget_account_code", "budget_account_name", "stage", "amount_crc",
                    "is_cumulative", "data_source", "source_url", "retrieval_date"
                ])
                writer.writeheader()
                for fact in all_facts:
                    writer.writerow(fact.to_dict())
            self.log(f"✓ Budget facts exported: {facts_file}", "INFO")
        
        # Export extraction log
        log_file = f"{output_dir}/cgr_extraction_log.txt"
        with open(log_file, "w", encoding="utf-8") as f:
            f.write("\n".join(self.extraction_log))
        self.log(f"✓ Extraction log exported: {log_file}", "INFO")
    
    def run_poc(self, output_dir: str = "."):
        """Execute the complete proof of concept"""
        self.log("=" * 70, "INFO")
        self.log("CGR-SIPP PoC: Municipal Budget Data Extraction", "INFO")
        self.log(f"Execution Date: {datetime.now().isoformat()}", "INFO")
        self.log("=" * 70, "INFO")
        
        # Phase 1: Discover institutions
        institutions = self.discover_municipalities()
        
        if not institutions:
            self.log("No municipalities discovered. Exiting.", "ERROR")
            return
        
        # Phase 2: Extract data
        all_results = {}
        for institution in institutions:
            for fiscal_year in FISCAL_YEARS:
                key = f"{institution.canonical_id}_{fiscal_year}"
                all_results[key] = self.extract_municipality_data(
                    institution, fiscal_year
                )
        
        # Phase 3: Validate
        validation_log = self.validate_extraction(
            {k: v for k in all_results.values() for v in [v]}
        )
        
        # Phase 4: Export
        self.export_results(all_results, institutions, output_dir)
        
        self.log("=" * 70, "INFO")
        self.log("PoC Execution Complete", "INFO")
        self.log("=" * 70, "INFO")


def main():
    if len(sys.argv) > 1:
        output_dir = sys.argv[1]
    else:
        output_dir = "."
    
    extractor = SIPPExtractor()
    extractor.run_poc(output_dir)


if __name__ == "__main__":
    main()
