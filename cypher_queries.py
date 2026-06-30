# cypher_queries.py
# Central repository for all Neo4j Cypher queries used in Yojana Sahayak.

# --- DATA INGESTION QUERIES (build_graph.py) ---

# Merge Scheme Node
CREATE_SCHEME_NODE = """
MERGE (s:Scheme {schemeId: $schemeId})
SET s.name = $name,
    s.description = $description,
    s.url = $url,
    s.applicationMode = $applicationMode
"""

# Merge Ministry Node
CREATE_MINISTRY_NODE = """
MERGE (m:Ministry {name: $ministryName})
"""

# Merge State Node
CREATE_STATE_NODE = """
MERGE (st:State {name: $stateName})
"""

# Merge AgeGroup Node
# We map ages into standardized buckets: 0-18, 18-35, 35-60, 60+
CREATE_AGE_GROUP_NODE = """
MERGE (a:AgeGroup {name: $name})
SET a.minAge = toInteger($minAge),
    a.maxAge = toInteger($maxAge)
"""

# Merge Gender Node
CREATE_GENDER_NODE = """
MERGE (g:Gender {name: $name})
"""

# Merge Category Node
CREATE_CATEGORY_NODE = """
MERGE (c:Category {name: $name})
"""

# Merge Income Node
CREATE_INCOME_NODE = """
MERGE (i:Income {name: $name})
SET i.bracket = $bracket
"""

# Merge Occupation Node
CREATE_OCCUPATION_NODE = """
MERGE (o:Occupation {name: $name})
"""

# Merge BenefitType Node
CREATE_BENEFIT_TYPE_NODE = """
MERGE (b:BenefitType {name: $name})
"""

# Establish Relationships
RELATE_SCHEME_MINISTRY = """
MATCH (s:Scheme {schemeId: $schemeId})
MATCH (m:Ministry {name: $ministryName})
MERGE (s)-[:BELONGS_TO]->(m)
"""

RELATE_SCHEME_STATE = """
MATCH (s:Scheme {schemeId: $schemeId})
MATCH (st:State {name: $stateName})
MERGE (s)-[:APPLICABLE_IN]->(st)
"""

RELATE_SCHEME_AGE = """
MATCH (s:Scheme {schemeId: $schemeId})
MATCH (a:AgeGroup {name: $ageGroupName})
MERGE (s)-[:ELIGIBLE_AGE]->(a)
"""

RELATE_SCHEME_GENDER = """
MATCH (s:Scheme {schemeId: $schemeId})
MATCH (g:Gender {name: $genderName})
MERGE (s)-[:ELIGIBLE_GENDER]->(g)
"""

RELATE_SCHEME_CATEGORY = """
MATCH (s:Scheme {schemeId: $schemeId})
MATCH (c:Category {name: $categoryName})
MERGE (s)-[:ELIGIBLE_CATEGORY]->(c)
"""

RELATE_SCHEME_INCOME = """
MATCH (s:Scheme {schemeId: $schemeId})
MATCH (i:Income {name: $incomeName})
MERGE (s)-[:ELIGIBLE_INCOME]->(i)
"""

RELATE_SCHEME_OCCUPATION = """
MATCH (s:Scheme {schemeId: $schemeId})
MATCH (o:Occupation {name: $occupationName})
MERGE (s)-[:ELIGIBLE_OCCUPATION]->(o)
"""

RELATE_SCHEME_BENEFIT = """
MATCH (s:Scheme {schemeId: $schemeId})
MATCH (b:BenefitType {name: $benefitName})
MERGE (s)-[:PROVIDES]->(b)
"""


# --- RUNTIME AGENT QUERIES ---

# Step 2: State-Based + Category + Occupation Pre-filtering
# Retrieves a pool of schemes matching the user's state, social category, and occupation
STATE_OCCUPATION_FILTER = """
MATCH (s:Scheme)-[:APPLICABLE_IN]->(st:State),
      (s)-[:ELIGIBLE_CATEGORY]->(c:Category),
      (s)-[:ELIGIBLE_OCCUPATION]->(o:Occupation)
WHERE st.name IN [$state, 'Central']
  AND c.name IN [$category, 'General']
  AND o.name = $occupation
RETURN DISTINCT s.schemeId AS schemeId, s.name AS name, s.description AS description, s.url AS url
LIMIT 100
"""

# Step 3 Branch B: Graph Traversal for related scheme types by benefit keywords
GET_SCHEMES_BY_BENEFIT = """
MATCH (s:Scheme)-[:PROVIDES]->(b:BenefitType)
WHERE toLower(b.name) CONTAINS toLower($intentKeyword)
RETURN DISTINCT s.schemeId AS schemeId, s.name AS name, s.description AS description, s.url AS url
"""

# Step 3 Traversal: Get schemes connected to top-K results via shared nodes
GET_CONNECTED_SCHEMES = """
MATCH (s1:Scheme)-[:ELIGIBLE_OCCUPATION|ELIGIBLE_CATEGORY|PROVIDES]->(node)<-[:ELIGIBLE_OCCUPATION|ELIGIBLE_CATEGORY|PROVIDES]-(s2:Scheme)
WHERE s1.schemeId IN $schemeIds AND s1.schemeId <> s2.schemeId
RETURN DISTINCT s2.schemeId AS schemeId, s2.name AS name, s2.description AS description, s2.url AS url
LIMIT 10
"""

# Step 4: Iterative Filters

# Age filter
FILTER_AGE = """
MATCH (s:Scheme)-[:ELIGIBLE_AGE]->(a:AgeGroup)
WHERE s.schemeId IN $schemeIds
  AND $userAge >= a.minAge AND $userAge <= a.maxAge
RETURN s.schemeId AS schemeId, s.name AS name, s.description AS description, s.url AS url
"""

# Income filter
FILTER_INCOME = """
MATCH (s:Scheme)-[:ELIGIBLE_INCOME]->(i:Income)
WHERE s.schemeId IN $schemeIds
  AND i.bracket = $incomeBracket
RETURN s.schemeId AS schemeId, s.name AS name, s.description AS description, s.url AS url
"""

# Gender filter
FILTER_GENDER = """
MATCH (s:Scheme)-[:ELIGIBLE_GENDER]->(g:Gender)
WHERE s.schemeId IN $schemeIds
  AND g.name IN [$gender, 'All']
RETURN s.schemeId AS schemeId, s.name AS name, s.description AS description, s.url AS url
"""
