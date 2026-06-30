# app.py
# Yojana Sahayak — Advanced Professional Streamlit UI
# Premium dark-mode design with split-panel layout, animated progress bar,
# avatar chat bubbles, live scheme count, and rich scheme recommendation cards.

import streamlit as st
import json
import time
import tools
from chatbot import ChatbotSession, QUESTIONS, get_live_count

# ─────────────────────────────────────────────
# PAGE CONFIG
# ─────────────────────────────────────────────
st.set_page_config(
    page_title="Yojana Sahayak | AI Scheme Discovery",
    page_icon="🏛️",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ─────────────────────────────────────────────
# PREMIUM CSS — Dark Glassmorphism + Animations
# ─────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&family=JetBrains+Mono:wght@400;500&display=swap');

/* ── Reset & Base ── */
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
html, body, [class*="css"] {
    font-family: 'Inter', system-ui, sans-serif;
    background: #070b14 !important;
    color: #e2e8f0;
}
[data-testid="stAppViewContainer"] { background: #070b14 !important; }
[data-testid="stSidebar"] { display: none !important; }
.block-container { padding: 0 !important; max-width: 100% !important; }
footer, header { display: none !important; }

/* ── Full Screen Layout ── */
.ys-root {
    display: grid;
    grid-template-columns: 340px 1fr;
    height: 100vh;
    overflow: hidden;
    background: #070b14;
}

/* ── Left Panel — Profile Dashboard ── */
.left-panel {
    background: linear-gradient(180deg, #0d1117 0%, #0a0f1a 100%);
    border-right: 1px solid rgba(16,185,129,0.15);
    display: flex;
    flex-direction: column;
    padding: 0;
    overflow-y: auto;
    height: 100vh;
}

.brand-header {
    padding: 28px 24px 20px;
    border-bottom: 1px solid rgba(255,255,255,0.06);
    background: linear-gradient(135deg, rgba(16,185,129,0.08) 0%, transparent 100%);
}
.brand-logo {
    font-size: 2.4rem;
    margin-bottom: 6px;
    display: block;
    animation: float 4s ease-in-out infinite;
}
@keyframes float {
    0%, 100% { transform: translateY(0px); }
    50% { transform: translateY(-6px); }
}
.brand-name {
    font-size: 1.45rem;
    font-weight: 800;
    background: linear-gradient(135deg, #10b981, #34d399, #6ee7b7);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    letter-spacing: -0.5px;
}
.brand-tagline {
    font-size: 0.72rem;
    color: #4b5563;
    font-weight: 500;
    letter-spacing: 0.5px;
    text-transform: uppercase;
    margin-top: 4px;
}

/* ── DB Status Pill ── */
.db-status-wrap { padding: 16px 24px; border-bottom: 1px solid rgba(255,255,255,0.04); }
.db-pill {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 8px 14px;
    border-radius: 30px;
    font-size: 0.78rem;
    font-weight: 600;
    letter-spacing: 0.3px;
}
.db-pill-online {
    background: rgba(16,185,129,0.12);
    border: 1px solid rgba(16,185,129,0.35);
    color: #10b981;
}
.db-pill-offline {
    background: rgba(245,158,11,0.10);
    border: 1px solid rgba(245,158,11,0.35);
    color: #f59e0b;
}
.db-dot {
    width: 7px; height: 7px;
    border-radius: 50%;
}
.db-dot-online { background: #10b981; box-shadow: 0 0 6px #10b981; animation: pulse 2s infinite; }
.db-dot-offline { background: #f59e0b; }
@keyframes pulse {
    0%, 100% { box-shadow: 0 0 6px #10b981; }
    50% { box-shadow: 0 0 14px #10b981; }
}

/* ── Progress Steps ── */
.progress-section { padding: 20px 24px; border-bottom: 1px solid rgba(255,255,255,0.04); }
.progress-label {
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 1px;
    color: #4b5563;
    margin-bottom: 14px;
}
.progress-bar-track {
    height: 4px;
    background: rgba(255,255,255,0.07);
    border-radius: 4px;
    overflow: hidden;
    margin-bottom: 16px;
}
.progress-bar-fill {
    height: 100%;
    background: linear-gradient(90deg, #10b981, #34d399);
    border-radius: 4px;
    transition: width 0.5s cubic-bezier(.4,0,.2,1);
    box-shadow: 0 0 12px rgba(16,185,129,0.5);
}
.step-dots {
    display: flex;
    gap: 6px;
    align-items: center;
}
.step-dot {
    height: 6px;
    border-radius: 3px;
    transition: all 0.3s ease;
}
.step-dot-done { background: #10b981; width: 18px; }
.step-dot-active { background: #34d399; width: 26px; box-shadow: 0 0 8px #34d399; }
.step-dot-todo { background: rgba(255,255,255,0.1); width: 6px; }

/* ── Citizen Profile Card ── */
.profile-section { padding: 20px 24px; flex-grow: 1; }
.section-title {
    font-size: 0.7rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 1px;
    color: #4b5563;
    margin-bottom: 14px;
}
.profile-grid { display: flex; flex-direction: column; gap: 8px; }
.profile-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 9px 13px;
    background: rgba(255,255,255,0.03);
    border-radius: 8px;
    border: 1px solid rgba(255,255,255,0.05);
    transition: all 0.2s;
}
.profile-row:hover { background: rgba(16,185,129,0.06); border-color: rgba(16,185,129,0.2); }
.profile-key { font-size: 0.78rem; color: #6b7280; font-weight: 500; }
.profile-val-filled {
    font-size: 0.82rem;
    color: #10b981;
    font-weight: 700;
    background: rgba(16,185,129,0.1);
    padding: 2px 8px;
    border-radius: 4px;
}
.profile-val-empty { font-size: 0.75rem; color: #374151; font-style: italic; }

/* ── Match Counter ── */
.match-counter {
    margin: 16px 24px 20px;
    padding: 16px 20px;
    background: linear-gradient(135deg, rgba(16,185,129,0.12), rgba(52,211,153,0.05));
    border: 1px solid rgba(16,185,129,0.25);
    border-radius: 12px;
    text-align: center;
}
.match-number {
    font-size: 2.4rem;
    font-weight: 800;
    background: linear-gradient(135deg, #10b981, #34d399);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    line-height: 1;
}
.match-label { font-size: 0.72rem; color: #6b7280; margin-top: 4px; letter-spacing: 0.5px; }

/* ── Action Buttons ── */
.action-section { padding: 0 24px 24px; display: flex; flex-direction: column; gap: 8px; }

/* ── Right Panel — Chat Interface ── */
.right-panel {
    display: flex;
    flex-direction: column;
    height: 100vh;
    overflow: hidden;
    background: #070b14;
}

/* ── Top bar ── */
.chat-topbar {
    padding: 18px 32px;
    border-bottom: 1px solid rgba(255,255,255,0.06);
    background: rgba(13,17,23,0.8);
    backdrop-filter: blur(20px);
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-shrink: 0;
}
.chat-topbar-title { font-size: 1.1rem; font-weight: 700; color: #f1f5f9; }
.chat-topbar-sub { font-size: 0.78rem; color: #4b5563; margin-top: 2px; }

/* ── Chat Messages ── */
.chat-messages {
    flex-grow: 1;
    overflow-y: auto;
    padding: 28px 32px;
    display: flex;
    flex-direction: column;
    gap: 20px;
    scroll-behavior: smooth;
}
.chat-messages::-webkit-scrollbar { width: 4px; }
.chat-messages::-webkit-scrollbar-track { background: transparent; }
.chat-messages::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.07); border-radius: 2px; }

/* ── Message Rows ── */
.msg-row { display: flex; gap: 12px; align-items: flex-start; animation: fadeSlideIn 0.35s ease; }
.msg-row-user { flex-direction: row-reverse; }
@keyframes fadeSlideIn {
    from { opacity: 0; transform: translateY(10px); }
    to   { opacity: 1; transform: translateY(0); }
}

/* ── Avatars ── */
.avatar {
    width: 36px;
    height: 36px;
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.1rem;
    flex-shrink: 0;
}
.avatar-bot {
    background: linear-gradient(135deg, #064e3b, #065f46);
    border: 1px solid rgba(16,185,129,0.4);
}
.avatar-user {
    background: linear-gradient(135deg, #1e3a5f, #1e40af);
    border: 1px solid rgba(59,130,246,0.4);
}

/* ── Bubbles ── */
.bubble {
    max-width: 72%;
    padding: 14px 18px;
    border-radius: 16px;
    font-size: 0.9rem;
    line-height: 1.65;
    word-break: break-word;
}
.bubble-bot {
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.07);
    border-top-left-radius: 4px;
    color: #e2e8f0;
}
.bubble-user {
    background: linear-gradient(135deg, #1d4ed8, #1e40af);
    border: 1px solid rgba(59,130,246,0.3);
    border-top-right-radius: 4px;
    color: #eff6ff;
}

/* ── Scheme Recommendation Cards ── */
.rec-cards-wrap { display: flex; flex-direction: column; gap: 12px; margin-top: 12px; }
.rec-card {
    background: linear-gradient(135deg, rgba(16,185,129,0.05), rgba(5,150,105,0.03));
    border: 1px solid rgba(16,185,129,0.2);
    border-radius: 14px;
    padding: 18px 20px;
    position: relative;
    overflow: hidden;
    transition: transform 0.2s, border-color 0.2s, box-shadow 0.2s;
}
.rec-card::before {
    content: '';
    position: absolute;
    top: 0; left: 0;
    width: 3px; height: 100%;
    background: linear-gradient(180deg, #10b981, #059669);
}
.rec-card:hover {
    transform: translateX(4px);
    border-color: rgba(16,185,129,0.45);
    box-shadow: 0 8px 32px rgba(16,185,129,0.1);
}
.rec-card-rank {
    position: absolute;
    top: 16px; right: 16px;
    font-size: 0.68rem;
    font-weight: 700;
    color: #10b981;
    background: rgba(16,185,129,0.1);
    border: 1px solid rgba(16,185,129,0.25);
    padding: 2px 8px;
    border-radius: 20px;
    letter-spacing: 0.3px;
}
.rec-card-name {
    font-size: 0.97rem;
    font-weight: 700;
    color: #f0fdf4;
    margin-bottom: 10px;
    padding-right: 60px;
}
.rec-card-body { display: flex; flex-direction: column; gap: 6px; }
.rec-card-row { display: flex; gap: 8px; align-items: flex-start; font-size: 0.83rem; }
.rec-card-icon { font-size: 0.9rem; flex-shrink: 0; margin-top: 1px; }
.rec-card-text { color: #94a3b8; line-height: 1.5; }
.rec-card-text strong { color: #e2e8f0; font-weight: 600; }
.rec-card-link {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    margin-top: 10px;
    padding: 5px 14px;
    background: linear-gradient(135deg, #10b981, #059669);
    color: #fff !important;
    font-size: 0.78rem;
    font-weight: 700;
    border-radius: 6px;
    text-decoration: none;
    letter-spacing: 0.3px;
    transition: opacity 0.2s;
}
.rec-card-link:hover { opacity: 0.85; text-decoration: none; }

/* ── Input Area ── */
.chat-input-area {
    padding: 20px 32px 24px;
    border-top: 1px solid rgba(255,255,255,0.06);
    background: rgba(13,17,23,0.9);
    backdrop-filter: blur(20px);
    flex-shrink: 0;
}
.quick-btns { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; }
.quick-btn {
    padding: 6px 14px;
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.1);
    border-radius: 20px;
    color: #94a3b8;
    font-size: 0.8rem;
    cursor: pointer;
    transition: all 0.2s;
}
.quick-btn:hover {
    background: rgba(16,185,129,0.1);
    border-color: rgba(16,185,129,0.4);
    color: #10b981;
}

/* ── Streamlit widget overrides ── */
[data-testid="stTextInput"] input {
    background: rgba(255,255,255,0.04) !important;
    border: 1px solid rgba(255,255,255,0.1) !important;
    border-radius: 12px !important;
    color: #e2e8f0 !important;
    padding: 12px 18px !important;
    font-size: 0.9rem !important;
    font-family: 'Inter', sans-serif !important;
    transition: border-color 0.2s !important;
}
[data-testid="stTextInput"] input:focus {
    border-color: rgba(16,185,129,0.5) !important;
    box-shadow: 0 0 0 3px rgba(16,185,129,0.1) !important;
    outline: none !important;
}
[data-testid="stTextInput"] input::placeholder { color: #374151 !important; }
[data-testid="stTextInput"] label { color: #4b5563 !important; font-size: 0.78rem !important; }

/* ── Streamlit button overrides ── */
[data-testid="stButton"] > button {
    width: 100%;
    border-radius: 10px !important;
    font-family: 'Inter', sans-serif !important;
    font-size: 0.85rem !important;
    font-weight: 600 !important;
    padding: 10px 16px !important;
    transition: all 0.2s !important;
    border: none !important;
}
.stButton-primary > button {
    background: linear-gradient(135deg, #10b981, #059669) !important;
    color: #fff !important;
}
.stButton-ghost > button {
    background: rgba(255,255,255,0.05) !important;
    color: #6b7280 !important;
    border: 1px solid rgba(255,255,255,0.08) !important;
}
[data-testid="stFormSubmitButton"] button {
    background: linear-gradient(135deg, #10b981, #059669) !important;
    color: white !important;
    border-radius: 10px !important;
    font-weight: 600 !important;
    width: 100% !important;
    padding: 11px !important;
}
[data-testid="stForm"] { border: none !important; padding: 0 !important; background: transparent !important; }
.stColumns [data-testid="stButton"] > button {
    background: rgba(255,255,255,0.04) !important;
    border: 1px solid rgba(255,255,255,0.1) !important;
    color: #94a3b8 !important;
    border-radius: 8px !important;
    font-size: 0.8rem !important;
    padding: 8px 10px !important;
}
.stColumns [data-testid="stButton"] > button:hover {
    background: rgba(16,185,129,0.1) !important;
    border-color: rgba(16,185,129,0.4) !important;
    color: #10b981 !important;
}

/* ── Divider ── */
hr { border: none; border-top: 1px solid rgba(255,255,255,0.06) !important; margin: 16px 0 !important; }
</style>
""", unsafe_allow_html=True)

# ─────────────────────────────────────────────
# SESSION STATE INIT
# ─────────────────────────────────────────────
if "chatbot" not in st.session_state:
    st.session_state.chatbot = ChatbotSession()
if "db_online" not in st.session_state:
    st.session_state.db_online = tools.get_db_driver() is not None

chatbot = st.session_state.chatbot
prof    = chatbot.profile

# ─────────────────────────────────────────────
# HELPER — render scheme recommendations
# ─────────────────────────────────────────────
def render_scheme_cards(content: str) -> str:
    """Parses plain-text recommendation content and wraps it in HTML rec-cards."""
    # If content doesn't contain scheme card markers, just return as-is
    if "Scheme Name:" not in content:
        return f"<p style='color:#94a3b8;font-size:.9rem;line-height:1.65'>{content.replace(chr(10),'<br>')}</p>"

    # Split on scheme entries
    parts  = content.split("Scheme Name:")
    prefix = parts[0].strip()
    cards_html = ""

    if prefix:
        cards_html += f"<p style='color:#94a3b8;font-size:.9rem;margin-bottom:14px'>{prefix.replace(chr(10),'<br>')}</p>"

    icons = {"Why you qualify": "✅", "Benefit": "💰", "How to apply": "📋", "Link": "🔗"}
    badge_colours = ["#10b981","#3b82f6","#f59e0b","#a78bfa","#ec4899"]

    for idx, part in enumerate(parts[1:], 1):
        lines = part.strip().splitlines()
        name  = lines[0].strip() if lines else f"Scheme {idx}"
        body_html = ""
        link_html = ""

        for line in lines[1:]:
            line = line.strip()
            if not line:
                continue
            matched = False
            for key, icon in icons.items():
                if line.startswith(key + ":"):
                    val = line[len(key)+1:].strip()
                    if key == "Link":
                        link_html = f'<a class="rec-card-link" href="{val}" target="_blank">🔗 Apply Now ↗</a>'
                    else:
                        body_html += f'<div class="rec-card-row"><span class="rec-card-icon">{icon}</span><span class="rec-card-text"><strong>{key}:</strong> {val}</span></div>'
                    matched = True
                    break
            if not matched and line:
                body_html += f'<div class="rec-card-row"><span class="rec-card-text">{line}</span></div>'

        colour = badge_colours[(idx - 1) % len(badge_colours)]
        cards_html += f"""
        <div class="rec-card" style="margin-bottom:10px">
            <div class="rec-card-rank" style="color:{colour};background:rgba(0,0,0,0.3);border-color:{colour}40">#{idx} MATCH</div>
            <div class="rec-card-name">{name}</div>
            <div class="rec-card-body">{body_html}</div>
            {link_html}
        </div>"""

    return cards_html

# ─────────────────────────────────────────────
# HELPER — profile fields for sidebar
# ─────────────────────────────────────────────
PROFILE_FIELDS = [
    ("📍 State/UT",   "state"),
    ("🎂 Age",        "age"),
    ("⚥  Gender",     "gender"),
    ("💼 Occupation", "occupation"),
    ("💵 Income",     "income"),
    ("🏷️ Category",   "category"),
]

def profile_row(label: str, val) -> str:
    if val is not None:
        return f'<div class="profile-row"><span class="profile-key">{label}</span><span class="profile-val-filled">{val}</span></div>'
    return f'<div class="profile-row"><span class="profile-key">{label}</span><span class="profile-val-empty">—</span></div>'

# ─────────────────────────────────────────────
# MAIN LAYOUT — 2 columns (left panel | chat)
# ─────────────────────────────────────────────
left_col, right_col = st.columns([1, 2.6], gap="small")

# ════════════════════════════════════════════
# LEFT PANEL
# ════════════════════════════════════════════
with left_col:
    # Brand
    st.markdown("""
    <div class="brand-header">
        <span class="brand-logo">🏛️</span>
        <div class="brand-name">Yojana Sahayak</div>
        <div class="brand-tagline">Hybrid Graph RAG · AI Scheme Discovery</div>
    </div>
    """, unsafe_allow_html=True)

    # DB Status
    if st.session_state.db_online:
        status_html = '<div class="db-pill db-pill-online"><div class="db-dot db-dot-online"></div>Neo4j — Star Schema Active</div>'
    else:
        status_html = '<div class="db-pill db-pill-offline"><div class="db-dot db-dot-offline"></div>FAISS Fallback Mode</div>'
    st.markdown(f'<div class="db-status-wrap">{status_html}</div>', unsafe_allow_html=True)

    # Progress Steps
    total_steps   = len(QUESTIONS)
    done_steps    = chatbot.step
    pct           = int((done_steps / total_steps) * 100)
    dots_html     = ""
    for i in range(total_steps):
        if i < done_steps:
            dots_html += '<div class="step-dot step-dot-done"></div>'
        elif i == done_steps:
            dots_html += '<div class="step-dot step-dot-active"></div>'
        else:
            dots_html += '<div class="step-dot step-dot-todo"></div>'

    st.markdown(f"""
    <div class="progress-section">
        <div class="progress-label">Profile Completion — {pct}%</div>
        <div class="progress-bar-track">
            <div class="progress-bar-fill" style="width:{pct}%"></div>
        </div>
        <div class="step-dots">{dots_html}</div>
    </div>
    """, unsafe_allow_html=True)

    # Citizen Profile
    rows_html = "".join(profile_row(label, prof.get(key)) for label, key in PROFILE_FIELDS)
    intent_val = ", ".join(prof.get("intent", [])) if prof.get("intent") else None
    rows_html += profile_row("🎯 Interest", intent_val)
    st.markdown(f"""
    <div class="profile-section">
        <div class="section-title">👤 Citizen Profile</div>
        <div class="profile-grid">{rows_html}</div>
    </div>
    """, unsafe_allow_html=True)

    # Match Counter
    match_count = get_live_count(prof)
    st.markdown(f"""
    <div class="match-counter">
        <div class="match-number">{match_count}</div>
        <div class="match-label">MATCHING SCHEMES FOUND</div>
    </div>
    """, unsafe_allow_html=True)

    # Action buttons
    if st.button("🔄  Refresh Connection", key="btn_refresh"):
        st.session_state.db_online = tools.get_db_driver() is not None
        st.rerun()
    if st.button("🧹  New Session", key="btn_reset"):
        st.session_state.chatbot = ChatbotSession()
        st.rerun()
    st.markdown("""
    <div style="padding:16px 0 0;text-align:center;font-size:0.68rem;color:#1f2937;letter-spacing:0.5px">
        AI LAUNCHPAD · YOJANA SAHAYAK v2.0
    </div>
    """, unsafe_allow_html=True)

# ════════════════════════════════════════════
# RIGHT PANEL — Chat Interface
# ════════════════════════════════════════════
with right_col:

    # Top bar
    step_label = f"Step {min(chatbot.step + 1, len(QUESTIONS))} of {len(QUESTIONS)}" if chatbot.step < len(QUESTIONS) else "Profile Complete ✓"
    st.markdown(f"""
    <div class="chat-topbar">
        <div>
            <div class="chat-topbar-title">💬 Chat with Yojana Sahayak</div>
            <div class="chat-topbar-sub">Aapke government schemes ke liye personalized guide • {step_label}</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Bootstrap welcome message ──────────────
    if not chatbot.history:
        chatbot.history.append({
            "role": "assistant",
            "content": QUESTIONS[0]["question"]
        })

    # ── Chat Messages ──────────────────────────
    chat_html = '<div class="chat-messages" id="chat-scroll">'
    for msg in chatbot.history:
        role    = msg["role"]
        content = msg["content"]
        if role == "assistant":
            rendered = render_scheme_cards(content)
            chat_html += f"""
            <div class="msg-row">
                <div class="avatar avatar-bot">🏛️</div>
                <div class="bubble bubble-bot">{rendered}</div>
            </div>"""
        else:
            safe = content.replace("<", "&lt;").replace(">", "&gt;")
            chat_html += f"""
            <div class="msg-row msg-row-user">
                <div class="avatar avatar-user">👤</div>
                <div class="bubble bubble-user">{safe}</div>
            </div>"""
    chat_html += '</div>'

    st.markdown(chat_html, unsafe_allow_html=True)

    # ── Auto-scroll to bottom ─────────────────
    st.markdown("""
    <script>
        const el = document.getElementById('chat-scroll');
        if(el) el.scrollTop = el.scrollHeight;
    </script>
    """, unsafe_allow_html=True)

    # ── Input Area ────────────────────────────
    st.markdown('<div class="chat-input-area">', unsafe_allow_html=True)

    # Quick-select option buttons
    if chatbot.step < len(QUESTIONS):
        opts = QUESTIONS[chatbot.step]["options"]
        if opts:
            st.markdown(f"<div style='font-size:0.72rem;color:#4b5563;margin-bottom:8px;font-weight:600;letter-spacing:0.5px'>QUICK SELECT</div>", unsafe_allow_html=True)
            btn_cols = st.columns(min(len(opts), 4))
            for i, opt in enumerate(opts):
                with btn_cols[i % len(btn_cols)]:
                    if st.button(opt, key=f"qb_{chatbot.step}_{i}"):
                        chatbot.process_user_message(opt)
                        st.rerun()

    # Text input form
    placeholder = "Type your reply or ask any scheme question..." if chatbot.step < len(QUESTIONS) else "Ask about any government scheme, pension, subsidy..."
    with st.form("chat_form", clear_on_submit=True):
        col_input, col_send = st.columns([5, 1])
        with col_input:
            user_text = st.text_input(
                label="",
                placeholder=placeholder,
                key="main_input",
                label_visibility="collapsed"
            )
        with col_send:
            submitted = st.form_submit_button("Send ➔")

        if submitted and user_text.strip():
            chatbot.process_user_message(user_text.strip())
            st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)
