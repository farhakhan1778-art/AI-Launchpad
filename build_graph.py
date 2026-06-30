# build_graph.py
# Phase 2: Ingest data into Neo4j Star Schema + Generate FAISS Index.
# Run this script after scraper.py. If Neo4j is not running, FAISS is still built.

import json
from neo4j import GraphDatabase
from langchain_core.documents import Document
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
import config
import cypher_queries

def get_neo4j_driver():
    """Attempts to connect to Neo4j database and returns a driver, or None."""
    try:
        driver = GraphDatabase.driver(
            config.NEO4J_URI,
            auth=(config.NEO4J_USERNAME, config.NEO4J_PASSWORD)
        )
        # Verify connection
        with driver.session() as session:
            session.run("RETURN 1")
        print("Successfully connected to Neo4j database!")
        return driver
    except Exception as e:
        print(f"WARNING: Could not connect to Neo4j database: {e}")
        print("The system will operate in fallback mode using FAISS only.")
        return None

def setup_standard_nodes(session):
    """Creates static metadata nodes like AgeGroups and Incomes for the Star Schema."""
    print("Setting up standard metadata nodes...")
    
    # 1. Standardized AgeGroups
    age_groups = [
        {"name": "0-18", "minAge": 0, "maxAge": 18},
        {"name": "18-35", "minAge": 18, "maxAge": 35},
        {"name": "35-60", "minAge": 35, "maxAge": 60},
        {"name": "60+", "minAge": 60, "maxAge": 120}
    ]
    for ag in age_groups:
        session.run(cypher_queries.CREATE_AGE_GROUP_NODE, **ag)
        
    # 2. Standardized Income Brackets
    income_brackets = [
        {"name": "Below1L", "bracket": "Below 1L"},
        {"name": "1to3L", "bracket": "1-3L"},
        {"name": "3to6L", "bracket": "3-6L"},
        {"name": "6to10L", "bracket": "6-10L"},
        {"name": "Above10L", "bracket": "Above 10L"}
    ]
    for ib in income_brackets:
        session.run(cypher_queries.CREATE_INCOME_NODE, name=ib["name"], bracket=ib["bracket"])

def map_age_to_groups(age_min, age_max):
    """Maps custom scheme age limits to standardized AgeGroup nodes."""
    groups = []
    # Standard groups: 0-18, 18-35, 35-60, 60+
    if age_min <= 18 and age_max >= 0:
        groups.append("0-18")
    if age_min <= 35 and age_max >= 18:
        groups.append("18-35")
    if age_min <= 60 and age_max >= 35:
        groups.append("35-60")
    if age_min <= 120 and age_max >= 60:
        groups.append("60+")
    return groups

def ingest_to_neo4j(driver, schemes):
    """Ingests the scraped schemes into the Neo4j database using the Star Schema."""
    print(f"Ingesting {len(schemes)} schemes into Neo4j...")
    
    with driver.session() as session:
        # Clear existing data to build a clean index
        print("Clearing old graph database contents...")
        session.run("MATCH (n) DETACH DELETE n")
        
        # Setup static Star Schema dimensions
        setup_standard_nodes(session)
        
        # Ingest schemes
        for idx, scheme in enumerate(schemes):
            elig = scheme["eligibility"]
            
            # Create core Scheme node
            session.run(
                cypher_queries.CREATE_SCHEME_NODE,
                schemeId=scheme["schemeId"],
                name=scheme["name"],
                description=scheme["description"],
                url=scheme["url"],
                applicationMode=elig["application_mode"]
            )
            
            # Create & relate Ministry
            session.run(cypher_queries.CREATE_MINISTRY_NODE, ministryName=scheme["ministry"])
            session.run(cypher_queries.RELATE_SCHEME_MINISTRY, schemeId=scheme["schemeId"], ministryName=scheme["ministry"])
            
            # Create & relate State
            session.run(cypher_queries.CREATE_STATE_NODE, stateName=scheme["state"])
            session.run(cypher_queries.RELATE_SCHEME_STATE, schemeId=scheme["schemeId"], stateName=scheme["state"])
            
            # Relate to standard AgeGroup nodes
            age_groups = map_age_to_groups(elig["age_min"], elig["age_max"])
            for ag in age_groups:
                session.run(cypher_queries.RELATE_SCHEME_AGE, schemeId=scheme["schemeId"], ageGroupName=ag)
                
            # Create & relate Genders
            for g in elig["genders"]:
                session.run(cypher_queries.CREATE_GENDER_NODE, name=g)
                session.run(cypher_queries.RELATE_SCHEME_GENDER, schemeId=scheme["schemeId"], genderName=g)
                
            # Create & relate Categories
            for c in elig["categories"]:
                session.run(cypher_queries.CREATE_CATEGORY_NODE, name=c)
                session.run(cypher_queries.RELATE_SCHEME_CATEGORY, schemeId=scheme["schemeId"], categoryName=c)
                
            # Relate to Income Brackets
            for ib in elig["income_brackets"]:
                # Income brackets nodes were created in setup_standard_nodes
                session.run(cypher_queries.RELATE_SCHEME_INCOME, schemeId=scheme["schemeId"], incomeName=ib)
                
            # Create & relate Occupations
            for occ in elig["occupations"]:
                session.run(cypher_queries.CREATE_OCCUPATION_NODE, name=occ)
                session.run(cypher_queries.RELATE_SCHEME_OCCUPATION, schemeId=scheme["schemeId"], occupationName=occ)
                
            # Create & relate Benefit Types
            for b in elig["benefits"]:
                session.run(cypher_queries.CREATE_BENEFIT_TYPE_NODE, name=b)
                session.run(cypher_queries.RELATE_SCHEME_BENEFIT, schemeId=scheme["schemeId"], benefitName=b)
                
            if (idx + 1) % 50 == 0:
                print(f"Processed {idx + 1} schemes...")

    print("Neo4j Star Schema ingestion completed!")

def build_faiss_index(schemes):
    """
    Creates and saves a local FAISS index containing scheme descriptions
    and structured eligibility criteria as text metadata.
    """
    print("Building local FAISS vector store...")
    documents = []
    
    for scheme in schemes:
        elig = scheme["eligibility"]
        
        # Combine all fields into a rich text chunk for high semantic relevance matching
        content = (
            f"Scheme Name: {scheme['name']}\n"
            f"Ministry: {scheme['ministry']}\n"
            f"State: {scheme['state']}\n"
            f"Description: {scheme['description']}\n"
            f"Eligibility Rules: Age range {elig['age_min']}-{elig['age_max']}. "
            f"Gender: {', '.join(elig['genders'])}. Caste categories: {', '.join(elig['categories'])}. "
            f"Occupations: {', '.join(elig['occupations'])}. Income brackets: {', '.join(elig['income_brackets'])}. "
            f"Benefits: {', '.join(elig['benefits'])}."
        )
        
        # Create langchain document, embedding ID is stored in metadata for cross-referencing
        doc = Document(
            page_content=content,
            metadata={
                "schemeId": scheme["schemeId"],
                "name": scheme["name"],
                "url": scheme["url"],
                "description": scheme["description"]
            }
        )
        documents.append(doc)
        
    print(f"Generating embeddings for {len(documents)} docs using model: '{config.EMBEDDING_MODEL_NAME}'")
    embeddings = HuggingFaceEmbeddings(model_name=config.EMBEDDING_MODEL_NAME)
    
    # Build vector store
    vector_store = FAISS.from_documents(documents, embeddings)
    
    # Save locally
    vector_store.save_local(str(config.FAISS_INDEX_PATH))
    print(f"FAISS index successfully saved to: {config.FAISS_INDEX_PATH}")

def main():
    print("=== STARTING PHASE 2: GRAPH BUILDING & FAISS INDEXING ===")
    
    # Load scraped schemes
    if not config.RAW_SCHEMES_PATH.exists():
        print(f"ERROR: Raw schemes file not found at: {config.RAW_SCHEMES_PATH}")
        print("Please run scraper.py first.")
        return
        
    with open(config.RAW_SCHEMES_PATH, "r", encoding="utf-8") as f:
        schemes = json.load(f)
        
    # 1. Build Neo4j Star Schema (if available)
    driver = get_neo4j_driver()
    if driver:
        try:
            ingest_to_neo4j(driver, schemes)
        except Exception as e:
            print(f"Error during ingestion: {e}")
        finally:
            driver.close()
            
    # 2. Build FAISS Index (Runs locally, always)
    build_faiss_index(schemes)
    print("=== PHASE 2 COMPLETED SUCCESSFULLY ===")

if __name__ == "__main__":
    main()
