import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[3]
load_dotenv(ROOT / ".env")

STORE_MODE = os.getenv("STORE_MODE", "memory")
FUSEKI_URL = os.getenv("FUSEKI_URL", "http://localhost:3030/kgmm")
ONTOLOGY_DIR = ROOT / "ontology"
DATA_DIR = ROOT / "data"
CORS_ORIGINS = [origin.strip() for origin in os.getenv(
    "CORS_ORIGINS", "http://localhost:3000,http://localhost:3001,http://127.0.0.1:3000,http://127.0.0.1:3001"
).split(",") if origin.strip()]

PREFIXES = """PREFIX kgmm: <http://example.org/kgmm/ontology#>
PREFIX kgr: <http://example.org/kgmm/resource/>
PREFIX ent: <http://example.org/kgmm/entity/>
PREFIX corpus: <http://example.org/kgmm/corpus/>
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX owl: <http://www.w3.org/2002/07/owl#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
PREFIX xsd: <http://www.w3.org/2001/XMLSchema#>
PREFIX wd: <http://www.wikidata.org/entity/>
PREFIX wdt: <http://www.wikidata.org/prop/direct/>
"""
