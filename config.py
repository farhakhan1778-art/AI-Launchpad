# config.py
# Configuration loader and constants for Yojana Sahayak.
# Now powered by Google Gemini (FREE tier — no credit card needed).

import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# Base directories
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# File paths
RAW_SCHEMES_PATH   = DATA_DIR / "schemes.json"
SAMPLE_SCHEMES_PATH = DATA_DIR / "sample_schemes.json"
FAISS_INDEX_PATH   = BASE_DIR / "faiss_index"

# ── Google Gemini (FREE) ──────────────────────────────────────────────────────
GOOGLE_API_KEY         = os.getenv("GOOGLE_API_KEY", "")
GEMINI_EXTRACTION_MODEL = os.getenv("GEMINI_EXTRACTION_MODEL", "gemini-1.5-flash")
GEMINI_CHAT_MODEL       = os.getenv("GEMINI_CHAT_MODEL",       "gemini-1.5-flash")

# ── Neo4j ─────────────────────────────────────────────────────────────────────
NEO4J_URI      = os.getenv("NEO4J_URI",      "bolt://127.0.0.1:7687")
NEO4J_USERNAME = os.getenv("NEO4J_USERNAME", "neo4j")
NEO4J_PASSWORD = os.getenv("NEO4J_PASSWORD", "")

# ── Embeddings (local, no API key needed) ─────────────────────────────────────
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"

VERBOSE = True

def get_neo4j_creds():
    return {"uri": NEO4J_URI, "username": NEO4J_USERNAME, "password": NEO4J_PASSWORD}

def print_config_summary():
    print("=== YOJANA SAHAYAK CONFIGURATION ===")
    print(f"Gemini Key Set : {'Yes ✓' if GOOGLE_API_KEY else 'No ✗'}")
    print(f"Extraction Model: {GEMINI_EXTRACTION_MODEL}")
    print(f"Chat Model      : {GEMINI_CHAT_MODEL}")
    print(f"Neo4j URI       : {NEO4J_URI}")
    print(f"Embedding Model : {EMBEDDING_MODEL_NAME} (local)")
    print("=====================================")

if __name__ == "__main__":
    print_config_summary()
