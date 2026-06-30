# tools.py
# Phase 3: Custom LangChain tools for Yojana Sahayak Graph RAG.
# Supports live Neo4j queries and automatic Python fallback filtering if Neo4j is offline.

import json
from langchain_core.tools import tool
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from neo4j import GraphDatabase
import config
import cypher_queries

# Initialize Embeddings
embeddings = HuggingFaceEmbeddings(model_name=config.EMBEDDING_MODEL_NAME)

# Load FAISS index if it exists
vector_store = None
if config.FAISS_INDEX_PATH.exists():
    try:
        vector_store = FAISS.load_local(
            str(config.FAISS_INDEX_PATH), 
            embeddings, 
            allow_dangerous_deserialization=True
        )
        print("FAISS index loaded successfully in tools.py")
    except Exception as e:
        print(f"Error loading FAISS index: {e}")

# Global Neo4j Driver cache
_neo4j_driver = None

def get_db_driver():
    """Returns cached Neo4j driver or attempts to connect if not cached."""
    global _neo4j_driver
    if _neo4j_driver is not None:
        try:
            # Quick check if connection is active
            with _neo4j_driver.session() as s:
                s.run("RETURN 1")
            return _neo4j_driver
        except Exception:
            _neo4j_driver = None
            
    try:
        driver = GraphDatabase.driver(
            config.NEO4J_URI,
            auth=(config.NEO4J_USERNAME, config.NEO4J_PASSWORD)
        )
        # Verify connection
        with driver.session() as session:
            session.run("RETURN 1")
        _neo4j_driver = driver
        return _neo4j_driver
    except Exception as e:
        print(f"DATABASE CONNECTION ERROR: {e}")
        return None

def load_schemes_json():
    """Fallback loader for schemes.json data."""
    try:
        with open(config.RAW_SCHEMES_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"Error loading fallback schemes: {e}")
        # Try loading sample schemes as a secondary fallback
        if config.SAMPLE_SCHEMES_PATH.exists():
            with open(config.SAMPLE_SCHEMES_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        return []

# --- TOOL DEFINITIONS ---

@tool
def execute_cypher_query(query: str, params: dict = None) -> str:
    """
    Executes a read Cypher query on the Neo4j database and returns the result as a string list.
    If Neo4j is not running, returns 'NEO4J_OFFLINE'.
    """
    driver = get_db_driver()
    if not driver:
        return "NEO4J_OFFLINE"
        
    try:
        if params is None:
            params = {}
        with driver.session() as session:
            result = session.run(query, **params)
            records = [dict(record) for record in result]
            return json.dumps(records)
    except Exception as e:
        return f"Database error: {str(e)}"

@tool
def get_state_occupation_shortlist(state: str, category: str, occupation: str) -> str:
    """
    Step 2: Shortlist schemes based on State, Social Category, and Occupation.
    Executes the pre-filter Cypher query or falls back to Python filter.
    Returns a JSON string listing matches.
    """
    driver = get_db_driver()
    params = {"state": state, "category": category, "occupation": occupation}
    
    if driver:
        try:
            with driver.session() as session:
                result = session.run(cypher_queries.STATE_OCCUPATION_FILTER, **params)
                records = [dict(record) for record in result]
                return json.dumps(records)
        except Exception as e:
            print(f"Neo4j shortlist failed: {e}. Falling back to Python...")
            
    # Python Fallback Filtering
    schemes = load_schemes_json()
    matches = []
    
    state_list = [state.lower(), "central"]
    cat_list = [category.lower(), "general"]
    occ_lower = occupation.lower()
    
    for s in schemes:
        s_state = s.get("state", "").lower()
        s_cats = [c.lower() for c in s.get("eligibility", {}).get("categories", [])]
        s_occs = [o.lower() for o in s.get("eligibility", {}).get("occupations", [])]
        
        # Check conditions
        state_match = s_state in state_list
        cat_match = any(c in cat_list for c in s_cats) or "general" in s_cats
        occ_match = occ_lower in s_occs
        
        if state_match and cat_match and occ_match:
            matches.append({
                "schemeId": s["schemeId"],
                "name": s["name"],
                "description": s["description"],
                "url": s["url"]
            })
            
    return json.dumps(matches[:100])

@tool
def vector_search_full(query: str, k: int = 10) -> str:
    """
    Searches the entire FAISS index for the top K semantically similar schemes.
    Returns results as a JSON string.
    """
    if not vector_store:
        return json.dumps({"error": "FAISS vector store is not available."})
        
    try:
        docs = vector_store.similarity_search(query, k=k)
        results = []
        for doc in docs:
            results.append({
                "schemeId": doc.metadata.get("schemeId"),
                "name": doc.metadata.get("name"),
                "url": doc.metadata.get("url"),
                "description": doc.metadata.get("description"),
                "score_text": doc.page_content[:200]
            })
        return json.dumps(results)
    except Exception as e:
        return json.dumps({"error": f"Vector search error: {str(e)}"})

@tool
def vector_search_shortlist_only(query: str, shortlisted_ids_json: str, k: int = 10) -> str:
    """
    Step 3 Branch A: Node-Level Vector Search.
    Searches the FAISS index for the query, restricting results to the provided list of scheme IDs.
    `shortlisted_ids_json` is a JSON string of a list of scheme ID strings.
    """
    if not vector_store:
        return json.dumps({"error": "FAISS vector store is not available."})
        
    try:
        shortlisted_ids = json.loads(shortlisted_ids_json)
        if not shortlisted_ids:
            return json.dumps([])
            
        shortlisted_set = set(shortlisted_ids)
        
        # Custom filtering function for FAISS search
        def filter_fn(metadata):
            return metadata.get("schemeId") in shortlisted_set
            
        docs = vector_store.similarity_search(query, k=k, filter=filter_fn)
        results = []
        for doc in docs:
            results.append({
                "schemeId": doc.metadata.get("schemeId"),
                "name": doc.metadata.get("name"),
                "url": doc.metadata.get("url"),
                "description": doc.metadata.get("description")
            })
        return json.dumps(results)
    except Exception as e:
        return json.dumps({"error": f"Shortlist vector search error: {str(e)}"})

@tool
def get_connected_schemes_graph(scheme_ids_json: str) -> str:
    """
    Step 3 Traversal: Given a list of scheme IDs, queries Neo4j to find other schemes 
    connected via shared eligibility metadata (occupations, categories, or benefits).
    If Neo4j is offline, returns an empty list.
    """
    driver = get_db_driver()
    if not driver:
        return json.dumps([]) # Fallback: return empty since graph traversal requires Neo4j
        
    try:
        scheme_ids = json.loads(scheme_ids_json)
        if not scheme_ids:
            return json.dumps([])
            
        with driver.session() as session:
            result = session.run(cypher_queries.GET_CONNECTED_SCHEMES, schemeIds=scheme_ids)
            records = [dict(record) for record in result]
            return json.dumps(records)
    except Exception as e:
        print(f"Neo4j connected schemes failed: {e}")
        return json.dumps([])

@tool
def apply_eligibility_filters(
    scheme_ids_json: str, 
    user_age: int, 
    user_gender: str, 
    income_bracket: str
) -> str:
    """
    Step 4: Standard Filter Loop.
    Applies Age, Income, and Gender eligibility filters to the input list of scheme IDs.
    Returns the final matching schemes list as JSON.
    """
    try:
        scheme_ids = json.loads(scheme_ids_json)
    except Exception:
        return json.dumps([])
        
    if not scheme_ids:
        return json.dumps([])
        
    driver = get_db_driver()
    
    # Attempt to query via Neo4j
    if driver:
        try:
            with driver.session() as session:
                # 1. Age Filter
                res_age = session.run(cypher_queries.FILTER_AGE, schemeIds=scheme_ids, userAge=user_age)
                ids_age = [r["schemeId"] for r in res_age]
                
                if not ids_age:
                    return json.dumps([])
                    
                # 2. Income Filter
                res_inc = session.run(cypher_queries.FILTER_INCOME, schemeIds=ids_age, incomeBracket=income_bracket)
                ids_inc = [r["schemeId"] for r in res_inc]
                
                if not ids_inc:
                    return json.dumps([])
                    
                # 3. Gender Filter
                res_gen = session.run(cypher_queries.FILTER_GENDER, schemeIds=ids_inc, gender=user_gender)
                records = [dict(record) for record in res_gen]
                
                return json.dumps(records)
        except Exception as e:
            print(f"Neo4j eligibility filters failed: {e}. Falling back to Python...")
            
    # Python Fallback In-Memory Eligibility Filtering
    schemes = load_schemes_json()
    scheme_map = {s["schemeId"]: s for s in schemes}
    
    gender_list = [user_gender.lower(), "all"]
    
    matches = []
    for s_id in scheme_ids:
        if s_id not in scheme_map:
            continue
        s = scheme_map[s_id]
        elig = s.get("eligibility", {})
        
        # Age check
        age_ok = elig.get("age_min", 0) <= user_age <= elig.get("age_max", 100)
        
        # Gender check
        s_genders = [g.lower() for g in elig.get("genders", [])]
        gender_ok = any(g in gender_list for g in s_genders) or "all" in s_genders
        
        # Income check
        # We check if scheme contains the exact bracket code
        # Code mapping: Below1L, 1to3L, 3to6L, 6to10L, Above10L
        # Normalize target bracket
        norm_bracket = income_bracket.replace(" ", "").replace("-", "to") # E.g. "Below 1L" -> "Below1L", "1-3L" -> "1to3L"
        # Allow case-insensitive search
        s_brackets = [b.lower() for b in elig.get("income_brackets", [])]
        income_ok = norm_bracket.lower() in s_brackets
        
        if age_ok and gender_ok and income_ok:
            matches.append({
                "schemeId": s["schemeId"],
                "name": s["name"],
                "description": s["description"],
                "url": s["url"]
            })
            
    return json.dumps(matches)
