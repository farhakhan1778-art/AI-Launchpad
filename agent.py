# agent.py
# Phase 3: Hybrid Graph RAG Agent — powered by Google Gemini (FREE tier).
# Executes 4-step pipeline: profile extraction, state filter,
# parallel vector+graph search, iterative eligibility filtering.

import json
from typing import List, Dict, Any, Optional
import google.generativeai as genai
import config
import tools
import cypher_queries

# ── Gemini Setup ──────────────────────────────────────────────────────────────
if config.GOOGLE_API_KEY:
    genai.configure(api_key=config.GOOGLE_API_KEY)
    extraction_model = genai.GenerativeModel(config.GEMINI_EXTRACTION_MODEL)
    chat_model       = genai.GenerativeModel(config.GEMINI_CHAT_MODEL)
    chat_llm         = chat_model          # alias used in chatbot.py
    print(f"✓ Gemini configured — model: {config.GEMINI_CHAT_MODEL}")
else:
    extraction_model = None
    chat_model       = None
    chat_llm         = None
    print("⚠ GOOGLE_API_KEY not set — running in template-only mode.")


# ── Profile Extraction ────────────────────────────────────────────────────────

def extract_profile_from_history(history_text: str, current_profile: Dict[str, Any]) -> Dict[str, Any]:
    """
    Step 1 — Uses Gemini Flash to parse conversation and update user profile.
    Falls back to returning the unchanged profile if LLM is unavailable.
    """
    if not extraction_model:
        return current_profile

    prompt = f"""
You are a strict JSON data extractor for Yojana Sahayak, an Indian government scheme chatbot.
Extract the user's profile from the conversation history and update only the fields where new information is available.

FIELDS TO EXTRACT:
- state      : Indian State/UT in Title Case (e.g. "Rajasthan", "Delhi", "Uttar Pradesh"). Use "Central" for central schemes.
- age        : Integer age (e.g. 28). Null if not mentioned.
- gender     : "Male", "Female", or "Transgender". Null if not mentioned.
- occupation : One of: "Farmer", "Student", "Salaried", "Business", "Unemployed". Null if not mentioned.
- income     : One of: "Below1L", "1to3L", "3to6L", "6to10L", "Above10L". Normalize from phrases like "below 1 lakh" → "Below1L".
- category   : One of: "General", "OBC", "SC", "ST", "Minority", "PWD". Null if not mentioned.
- intent     : List of specific scheme topics e.g. ["crop insurance", "education loan"]. Empty list if none.

CURRENT PROFILE (update only changed fields):
{json.dumps(current_profile, indent=2)}

CONVERSATION HISTORY:
{history_text}

Reply with ONLY a raw JSON object. No markdown, no code fences, no explanation.
"""
    try:
        response = extraction_model.generate_content(prompt)
        text = response.text.strip()
        # Strip markdown code fences if present
        if text.startswith("```"):
            text = "\n".join(text.split("\n")[1:])
        if text.endswith("```"):
            text = "\n".join(text.split("\n")[:-1])
        text = text.strip()

        extracted = json.loads(text)
        updated   = current_profile.copy()

        for key in ["state", "age", "gender", "occupation", "income", "category"]:
            if extracted.get(key) is not None:
                updated[key] = extracted[key]
        if extracted.get("intent"):
            updated["intent"] = list(set(updated.get("intent", []) + extracted["intent"]))

        return updated
    except Exception as e:
        print(f"Profile extraction error: {e}")
        return current_profile


# ── Fallback helpers ──────────────────────────────────────────────────────────

def get_fallback_benefit_search(intent_keyword: str) -> List[Dict[str, Any]]:
    """Python fallback: keyword match on benefit types."""
    schemes  = tools.load_schemes_json()
    keyword  = intent_keyword.lower()
    matches  = []
    for s in schemes:
        benefits = [b.lower() for b in s.get("eligibility", {}).get("benefits", [])]
        if any(keyword in b for b in benefits) or keyword in s.get("name", "").lower() or keyword in s.get("description", "").lower():
            matches.append({
                "schemeId":    s["schemeId"],
                "name":        s["name"],
                "description": s["description"],
                "url":         s["url"]
            })
    return matches


def get_fallback_connected_schemes(scheme_ids: List[str]) -> List[Dict[str, Any]]:
    """Python fallback: find schemes sharing categories/occupations/benefits."""
    schemes    = tools.load_schemes_json()
    scheme_map = {s["schemeId"]: s for s in schemes}
    ref_cats, ref_occs, ref_benefits = set(), set(), set()

    for sid in scheme_ids:
        if sid in scheme_map:
            e = scheme_map[sid].get("eligibility", {})
            ref_cats.update(e.get("categories", []))
            ref_occs.update(e.get("occupations", []))
            ref_benefits.update(e.get("benefits", []))

    matches = []
    for s in schemes:
        if s["schemeId"] in scheme_ids:
            continue
        e = s.get("eligibility", {})
        if (any(c in ref_cats for c in e.get("categories", [])) or
                any(o in ref_occs for o in e.get("occupations", [])) or
                any(b in ref_benefits for b in e.get("benefits", []))):
            matches.append({
                "schemeId":    s["schemeId"],
                "name":        s["name"],
                "description": s["description"],
                "url":         s["url"]
            })
            if len(matches) >= 10:
                break
    return matches


def _build_recommendation_text(recommendations: List[Dict], profile: Dict) -> str:
    """
    Template-based fallback response when LLM is unavailable.
    Produces clean readable output.
    """
    if not recommendations:
        return "Abhi koi exact match nahi mila. Kripya myscheme.gov.in par search karein."

    lines = ["Aapke liye yeh top schemes hain:\n"]
    for idx, rec in enumerate(recommendations, 1):
        lines.append(f"Scheme Name: {rec['name']}")
        lines.append(f"Why you qualify: Matches your profile — {profile.get('occupation','')}, {profile.get('state','')}, {profile.get('category','')}")
        lines.append(f"Benefit: {rec['description'][:120]}...")
        lines.append(f"How to apply: Visit the official portal or nearest CSC center")
        lines.append(f"Link: {rec['url']}")
        lines.append("")
    return "\n".join(lines)


# ── Main Pipeline ─────────────────────────────────────────────────────────────

def run_hybrid_rag_pipeline(
    user_query: str,
    chat_history_text: str,
    current_profile: Dict[str, Any]
) -> Dict[str, Any]:
    """
    4-Step Hybrid Graph RAG Pipeline:
    1. Extract / update user profile via Gemini.
    2. Pre-filter by State + Category + Occupation (Neo4j or Python fallback).
    3. Hybrid parallel search: FAISS vector + Cypher benefit traversal.
    4. Iterative eligibility filters: Age, Income, Gender.
    Returns top-5 scheme recommendations + formatted response text.
    """

    # ── Step 1: Profile Update ─────────────────────────────────────────────────
    profile = extract_profile_from_history(chat_history_text, current_profile)
    print(f"[Pipeline] Profile → {profile}")

    has_min = profile.get("state") and profile.get("category") and profile.get("occupation")
    if not has_min:
        return {"profile": profile, "shortlist_count": 0, "recommendations": [], "response": ""}

    # ── Step 2: State / Category / Occupation Shortlist ────────────────────────
    shortlist_json  = tools.get_state_occupation_shortlist.func(
        state=profile["state"],
        category=profile["category"],
        occupation=profile["occupation"]
    )
    shortlist       = json.loads(shortlist_json)
    shortlist_ids   = [s["schemeId"] for s in shortlist]
    shortlist_count = len(shortlist_ids)
    print(f"[Pipeline] Shortlisted pool → {shortlist_count} schemes")

    if shortlist_count == 0:
        return {
            "profile": profile,
            "shortlist_count": 0,
            "recommendations": [],
            "response": "Is profile ke liye koi matching scheme nahi mili. Kripya myscheme.gov.in par check karein."
        }

    # ── Step 3: Hybrid Graph RAG (vector + graph traversal) ───────────────────
    candidates = []

    if profile.get("intent"):
        intent_str = " ".join(profile["intent"]) + " " + user_query

        # Branch A — Vector search within shortlisted pool
        vec_json = tools.vector_search_shortlist_only.func(
            query=intent_str,
            shortlisted_ids_json=json.dumps(shortlist_ids),
            k=10
        )
        vec_res = json.loads(vec_json)

        # Branch B — Cypher benefit keyword lookup
        benefit_res = []
        for kw in profile["intent"]:
            cypher_res = tools.execute_cypher_query.func(
                cypher_queries.GET_SCHEMES_BY_BENEFIT, {"intentKeyword": kw}
            )
            if cypher_res == "NEO4J_OFFLINE":
                benefit_res.extend(get_fallback_benefit_search(kw))
            else:
                try:
                    benefit_res.extend(json.loads(cypher_res))
                except Exception:
                    pass

        # Merge & deduplicate (keep only schemes in shortlisted pool)
        direct = {s["schemeId"]: s for s in vec_res + benefit_res if s["schemeId"] in shortlist_ids}
        direct_ids = list(direct.keys())

        # Graph traversal for connected schemes
        traversed = []
        if direct_ids:
            trav_json  = tools.get_connected_schemes_graph.func(json.dumps(direct_ids[:5]))
            traversed  = json.loads(trav_json)
            if not traversed:
                traversed = get_fallback_connected_schemes(direct_ids[:5])

        all_candidates = direct.copy()
        for s in traversed:
            if s["schemeId"] not in all_candidates and s["schemeId"] in shortlist_ids:
                all_candidates[s["schemeId"]] = s

        candidates = list(all_candidates.values())
    else:
        # No special intent — use the full shortlisted pool
        candidates = shortlist

    candidate_ids = [s["schemeId"] for s in candidates]

    # ── Step 4: Iterative Eligibility Filters ─────────────────────────────────
    user_age    = profile.get("age")
    user_gender = profile.get("gender")
    user_income = profile.get("income")

    if user_age is not None or user_gender is not None or user_income is not None:
        age_f    = user_age    if user_age    is not None else 30
        gender_f = user_gender if user_gender is not None else "All"
        income_f = user_income if user_income is not None else "Below1L"

        filtered_json       = tools.apply_eligibility_filters.func(
            scheme_ids_json=json.dumps(candidate_ids),
            user_age=int(age_f),
            user_gender=gender_f,
            income_bracket=income_f
        )
        filtered_candidates = json.loads(filtered_json)

        # Recovery: if over-filtered and some fields were missing, relax
        if not filtered_candidates and (user_age is None or user_gender is None or user_income is None):
            filtered_candidates = candidates[:10]
    else:
        filtered_candidates = candidates[:10]

    recommendations = filtered_candidates[:5]
    print(f"[Pipeline] Final recommendations → {len(recommendations)}")

    # ── LLM Response Generation ───────────────────────────────────────────────
    if chat_model and recommendations:
        rec_context = ""
        for i, r in enumerate(recommendations, 1):
            rec_context += f"Scheme {i}:\nName: {r['name']}\nDescription: {r['description']}\nURL: {r['url']}\n\n"

        prompt = f"""
You are Yojana Sahayak, a warm and knowledgeable AI assistant helping Indian citizens discover government schemes.

PERSONALITY: Warm, friendly, encouraging. Use simple English naturally mixed with a few Hindi words (Namaste, aapke liye, yojana, bahut accha).
Never be robotic. Never dump a wall of text.

USER PROFILE:
- State: {profile.get('state')}
- Age: {profile.get('age')}
- Gender: {profile.get('gender')}
- Occupation: {profile.get('occupation')}
- Income: {profile.get('income')}
- Category: {profile.get('category')}

RETRIEVED SCHEMES (use ONLY these, do not invent):
{rec_context}

INSTRUCTIONS:
- Write a warm 1-line intro acknowledging their profile.
- Recommend the top 3-5 schemes using EXACTLY this format for each:

Scheme Name: [exact name from context]
Why you qualify: [specific reason matching their profile — mention state, occupation, category]
Benefit: [what they will receive — be specific with amounts if mentioned]
How to apply: [Online / Offline / CSC center — based on scheme context]
Link: [exact URL from context]

- End with one encouraging sentence.
- Keep each card concise. Total response under 400 words.
"""
        try:
            response      = chat_model.generate_content(prompt)
            response_text = response.text
        except Exception as e:
            print(f"Gemini generation error: {e}")
            response_text = _build_recommendation_text(recommendations, profile)
    else:
        response_text = _build_recommendation_text(recommendations, profile)

    return {
        "profile":          profile,
        "shortlist_count":  shortlist_count,
        "recommendations":  recommendations,
        "response":         response_text
    }
