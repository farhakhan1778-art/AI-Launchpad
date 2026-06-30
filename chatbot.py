# chatbot.py
# Phase 4 (Advanced): Dynamic Questionnaire Manager.
# Supports smart context-switching, allowing free-form questions during
# the profile builder phase, and computes live scheme match counts.

import json
from typing import Dict, Any, List, Tuple
import tools
import agent

# Questions mapping
QUESTIONS = [
    {
        "field": "state",
        "question": "Namaste! I am Yojana Sahayak. Which state or Union Territory do you live in?",
        "options": ["Rajasthan", "Uttar Pradesh", "Delhi", "Madhya Pradesh", "Maharashtra", "Central", "Other"]
    },
    {
        "field": "age",
        "question": "Aapke state ke schemes ready hain! How old are you?",
        "options": [] # Open numeric input
    },
    {
        "field": "gender",
        "question": "Dhanyawad. What is your gender?",
        "options": ["Male", "Female", "Transgender"]
    },
    {
        "field": "occupation",
        "question": "Almost halfway! What is your occupation?",
        "options": ["Farmer", "Student", "Salaried", "Business", "Unemployed"]
    },
    {
        "field": "income",
        "question": "What is your annual household income?",
        "options": ["Below 1L", "1-3L", "3-6L", "6-10L", "Above 10L"]
    },
    {
        "field": "category",
        "question": "Perfect. What is your social category?",
        "options": ["General", "OBC", "SC", "ST", "Minority", "PWD"]
    },
    {
        "field": "intent_topic",
        "question": "Last question: What kind of help are you looking for? (e.g., Education support, Farming help, Health insurance, or type 'All')",
        "options": ["Education", "Agriculture", "Health", "Housing", "Business", "Financial aid", "All"]
    }
]

def get_live_count(profile: Dict[str, Any]) -> int:
    """Calculates the count of schemes matching the user's current partial profile."""
    schemes = tools.load_schemes_json()
    count = 0
    
    state = profile.get("state")
    age = profile.get("age")
    gender = profile.get("gender")
    occupation = profile.get("occupation")
    income = profile.get("income")
    category = profile.get("category")
    
    for s in schemes:
        if state and s.get("state").lower() not in [state.lower(), "central"]:
            continue
        if age is not None:
            elig = s.get("eligibility", {})
            if not (elig.get("age_min", 0) <= age <= elig.get("age_max", 100)):
                continue
        if gender:
            elig = s.get("eligibility", {})
            genders = [g.lower() for g in elig.get("genders", [])]
            if gender.lower() not in genders and "all" not in genders:
                continue
        if occupation:
            elig = s.get("eligibility", {})
            occs = [o.lower() for o in elig.get("occupations", [])]
            if occupation.lower() not in occs:
                continue
        if income:
            elig = s.get("eligibility", {})
            norm_inc = income.replace(" ", "").replace("-", "to").lower()
            brackets = [b.lower() for b in elig.get("income_brackets", [])]
            if norm_inc not in brackets:
                continue
        if category:
            elig = s.get("eligibility", {})
            cats = [c.lower() for c in elig.get("categories", [])]
            if category.lower() not in cats and "general" not in cats:
                continue
        count += 1
    return count

def is_general_question(message: str) -> bool:
    """Heuristic check to see if the user is asking a general question instead of answering."""
    msg = message.lower()
    keywords = ["what", "how", "why", "who", "which", "where", "explain", "details", "tell me about", "is there", "yojana", "scheme", "loan", "subsidy"]
    return any(kw in msg for kw in keywords) or "?" in msg

class ChatbotSession:
    """Manages the state and context-aware chatbot questionnaire flow."""
    
    def __init__(self):
        self.profile = {
            "state": None,
            "age": None,
            "gender": None,
            "occupation": None,
            "income": None,
            "category": None,
            "intent": []
        }
        self.step = 0
        self.history = []
        self.completed = False
        
    def process_user_message(self, user_message: str) -> str:
        """Processes message, handles context switching, and updates conversation."""
        self.history.append({"role": "user", "content": user_message})
        chat_history_str = "\n".join([f"{h['role']}: {h['content']}" for h in self.history[-6:]])
        
        # Smart Context-Switching: If user asks a general question during the questionnaire
        if self.step < len(QUESTIONS) and is_general_question(user_message):
            # Run the search immediately to answer their question
            search_res = tools.vector_search_full.func(query=user_message, k=3)
            search_docs = json.loads(search_res)
            
            context = ""
            for d in search_docs:
                context += f"Scheme: {d['name']}\nDescription: {d['description']}\nLink: {d['url']}\n\n"
                
            prompt = f"""
            You are Yojana Sahayak. The user is in the middle of a questionnaire but asked a side question: "{user_message}".
            Answer their question clearly using the provided context. Once you answer, politely remind them of the profile questionnaire and ask the current question: "{QUESTIONS[self.step]['question']}".
            
            CONTEXT:
            {context}
            """
            
            if agent.chat_llm:
                try:
                    res = agent.chat_llm.generate_content(prompt)
                    bot_response = res.text
                except Exception as e:
                    bot_response = f"I found some schemes regarding that. Let's continue: {QUESTIONS[self.step]['question']}"
            else:
                bot_response = f"I found this scheme: {search_docs[0]['name'] if search_docs else 'myscheme.gov.in'}. Let's continue our profile: {QUESTIONS[self.step]['question']}"
                
            self.history.append({"role": "assistant", "content": bot_response})
            return bot_response

        # Update profile based on current step
        if self.step < len(QUESTIONS):
            field = QUESTIONS[self.step]["field"]
            if field == "age":
                try:
                    digits = "".join(filter(str.isdigit, user_message))
                    self.profile["age"] = int(digits)
                except ValueError:
                    self.profile["age"] = 30 # default
            elif field == "intent_topic":
                if user_message.lower() not in ["all", "other", "none"]:
                    self.profile["intent"] = [user_message.strip()]
            else:
                self.profile[field] = user_message.strip()
                
            self.step += 1

        # Run background LLM profiling check
        self.profile = agent.extract_profile_from_history(chat_history_str, self.profile)
        live_count = get_live_count(self.profile)
        
        bot_response = ""
        # Create transitions
        if self.step == 1:
            state_name = self.profile.get('state', 'your state')
            bot_response = f"Bahut accha! Found {live_count} schemes for {state_name} + Central. "
        elif self.step == 2:
            bot_response = f"Got it, {self.profile['age']} years. "
        elif self.step == 3:
            bot_response = f"Perfect. "
        elif self.step == 4:
            bot_response = f"Broad matching: found {live_count} schemes for {self.profile['occupation']}s. "
        elif self.step == 5:
            bot_response = f"Narrowed to {live_count} schemes. "
        elif self.step == 6:
            bot_response = f"Profile almost complete. "
        else:
            self.completed = True
            bot_response = "Great! Here is your complete profile evaluation: "

        # Generate recommendation
        if self.step >= 4:
            pipeline_res = agent.run_hybrid_rag_pipeline(
                user_query=user_message,
                chat_history_text=chat_history_str,
                current_profile=self.profile
            )
            self.profile = pipeline_res["profile"]
            
            if pipeline_res["recommendations"]:
                bot_response += "\n\n" + pipeline_res["response"]
            else:
                bot_response += "\n\nNo exact matches found. Try searching on myscheme.gov.in."
                
            if self.step < len(QUESTIONS):
                bot_response += f"\n\nRefining matches... {QUESTIONS[self.step]['question']}"
        else:
            bot_response += QUESTIONS[self.step]["question"]

        self.history.append({"role": "assistant", "content": bot_response})
        return bot_response
