"""
Curio — Streamlit Frontend
Glassmorphism-themed UI with sequential screen transitions.
"""

import streamlit as st
import requests
import json

# ──────────────────────────────────────────────
# Page Config
# ──────────────────────────────────────────────
st.set_page_config(
    page_title="Curio",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="collapsed",
)

API_BASE = "http://localhost:8000"

# ──────────────────────────────────────────────
# Session State Initialization
# ──────────────────────────────────────────────
defaults = {
    "screen": "form",
    "topic": "",
    "level": "Simple",
    "time_budget": "",
    "preference": "",
    "prerequisites": [],
    "roadmap": None,
    "completion_cache": {},
    "chat_history": [],
    "chat_subtopic": "",
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


# ──────────────────────────────────────────────
# Custom CSS — Glassmorphism Theme
# ──────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

/* ── Global ── */
html, body, .stApp {
    background: #08090d !important;
    color: #e0e0e8 !important;
    font-family: 'Inter', sans-serif !important;
}
.stApp > header { background: transparent !important; }
[data-testid="stSidebar"] {
    background: #0e1018 !important;
    border-right: 1px solid rgba(255,255,255,0.07);
}

/* ── Hide default Streamlit branding ── */
#MainMenu, footer, [data-testid="stDecoration"] { display: none !important; }

/* ── Glass card ── */
.glass-card {
    background: rgba(20, 22, 32, 0.75);
    border: 1px solid rgba(255,255,255,0.09);
    border-radius: 16px;
    padding: 2rem;
    backdrop-filter: blur(20px);
    -webkit-backdrop-filter: blur(20px);
    margin-bottom: 1.2rem;
    transition: border-color 0.3s ease, box-shadow 0.3s ease;
}
.glass-card:hover {
    border-color: rgba(109, 92, 255, 0.3);
    box-shadow: 0 0 30px rgba(109, 92, 255, 0.06);
}

/* ── Headings ── */
.hero-title {
    font-size: 2.6rem; font-weight: 700;
    background: linear-gradient(135deg, #6d5cff 0%, #a78bfa 50%, #6d5cff 100%);
    -webkit-background-clip: text; -webkit-text-fill-color: transparent;
    text-align: center; margin-bottom: 0.3rem;
}
.hero-sub {
    text-align: center; color: #8888a0; font-size: 1.05rem;
    margin-bottom: 2.5rem; font-weight: 300;
}
.section-title {
    font-size: 1.35rem; font-weight: 600; color: #c8c8e0;
    margin-bottom: 1rem; display: flex; align-items: center; gap: 0.5rem;
}

/* ── Primary button ── */
.stButton > button, button[kind="primary"] {
    background: linear-gradient(135deg, #6d5cff, #8b7aff) !important;
    color: white !important; border: none !important;
    border-radius: 10px !important; padding: 0.6rem 2rem !important;
    font-weight: 600 !important; font-size: 0.95rem !important;
    transition: all 0.3s ease !important; width: 100%;
}
.stButton > button:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 6px 25px rgba(109,92,255,0.35) !important;
}

/* ── Inputs ── */
.stTextInput > div > div > input,
.stSelectbox > div > div,
.stTextArea > div > div > textarea {
    background: #1a1c2e !important; color: #e0e0e8 !important;
    border: 1px solid rgba(255,255,255,0.1) !important;
    border-radius: 10px !important;
}
.stTextInput > div > div > input:focus,
.stTextArea > div > div > textarea:focus {
    border-color: #6d5cff !important;
    box-shadow: 0 0 0 2px rgba(109,92,255,0.2) !important;
}
label { color: #a0a0b8 !important; font-weight: 500 !important; }

/* ── Checkbox ── */
.stCheckbox label span { color: #c8c8e0 !important; }

/* ── Expander ── */
.streamlit-expanderHeader {
    background: rgba(20, 22, 32, 0.6) !important;
    border: 1px solid rgba(255,255,255,0.08) !important;
    border-radius: 12px !important; color: #d0d0e0 !important;
    font-weight: 500 !important;
}
details[data-testid="stExpander"] {
    background: rgba(20, 22, 32, 0.5) !important;
    border: 1px solid rgba(255,255,255,0.08) !important;
    border-radius: 12px !important;
}

/* ── Timeline dot ── */
.timeline-dot {
    width: 14px; height: 14px; border-radius: 50%;
    background: #6d5cff; display: inline-block;
    box-shadow: 0 0 10px rgba(109,92,255,0.5);
    margin-right: 0.6rem; vertical-align: middle;
}
.timeline-dot.done { background: #34d399; box-shadow: 0 0 10px rgba(52,211,153,0.5); }

/* ── Badges ── */
.badge {
    display: inline-block; padding: 3px 10px; border-radius: 20px;
    font-size: 0.75rem; font-weight: 600; margin-right: 6px; margin-bottom: 4px;
}
.badge-concept { background: rgba(109,92,255,0.15); color: #a78bfa; }
.badge-easy { background: rgba(52,211,153,0.15); color: #34d399; }
.badge-medium { background: rgba(251,191,36,0.15); color: #fbbf24; }
.badge-hard { background: rgba(248,113,113,0.15); color: #f87171; }
.badge-type { background: rgba(96,165,250,0.15); color: #60a5fa; }

/* ── Resource card ── */
.resource-card {
    background: rgba(26, 28, 46, 0.6); border: 1px solid rgba(255,255,255,0.06);
    border-radius: 10px; padding: 0.8rem 1rem; margin-bottom: 0.5rem;
    transition: border-color 0.2s;
}
.resource-card:hover { border-color: rgba(109,92,255,0.25); }
.resource-card a { color: #818cf8 !important; text-decoration: none; font-weight: 500; }
.resource-card a:hover { text-decoration: underline; }

/* ── Link list (expandable) ── */
.link-list-container {
    margin-top: 0.5rem;
    margin-left: 0.5rem;
}
.link-list-toggle {
    cursor: pointer;
    color: #818cf8;
    font-size: 0.82rem;
    font-weight: 500;
    padding: 4px 0;
    user-select: none;
    display: inline-flex;
    align-items: center;
    gap: 4px;
}
.link-list-toggle:hover {
    color: #a78bfa;
}
.link-item {
    background: rgba(20, 22, 32, 0.5);
    border: 1px solid rgba(255,255,255,0.05);
    border-radius: 8px;
    padding: 0.5rem 0.75rem;
    margin-bottom: 0.35rem;
    transition: border-color 0.2s, background 0.2s;
}
.link-item:hover {
    border-color: rgba(109,92,255,0.2);
    background: rgba(30, 32, 52, 0.7);
}
.link-item a {
    color: #818cf8 !important;
    text-decoration: none;
    font-size: 0.85rem;
    font-weight: 500;
}
.link-item a:hover { text-decoration: underline; }
.link-item .link-snippet {
    color: #6a6a80;
    font-size: 0.75rem;
    margin-top: 2px;
    line-height: 1.3;
}
.link-count-badge {
    display: inline-block;
    background: rgba(109,92,255,0.15);
    color: #a78bfa;
    font-size: 0.7rem;
    font-weight: 600;
    padding: 1px 7px;
    border-radius: 10px;
    margin-left: 6px;
}
.no-links-msg {
    color: #555570;
    font-size: 0.8rem;
    font-style: italic;
    padding: 0.3rem 0;
}

/* ── Chat ── */
[data-testid="stChatMessage"] {
    background: rgba(20, 22, 32, 0.5) !important;
    border: 1px solid rgba(255,255,255,0.06) !important;
    border-radius: 12px !important;
}

/* ── Spinner ── */
.stSpinner > div { color: #6d5cff !important; }
</style>
""", unsafe_allow_html=True)


# ──────────────────────────────────────────────
# Helper: centered container
# ──────────────────────────────────────────────
def centered(max_px: int = 580):
    """Return a container column centered on the page."""
    pad = max(0, (100 - int(max_px / 14)) // 2)
    _, col, _ = st.columns([pad, 100 - 2 * pad, pad])
    return col


# ══════════════════════════════════════════════
# SCREEN: Intake Form
# ══════════════════════════════════════════════
def render_form():
    col = centered(580)
    with col:
        st.markdown('<p class="hero-title">🎓 Curio</p>', unsafe_allow_html=True)
        st.markdown(
            '<p class="hero-sub">Tell us what you want to learn and we\'ll craft a personalized roadmap.</p>',
            unsafe_allow_html=True,
        )

        # st.markdown('<div class="glass-card">', unsafe_allow_html=True)

        topic = st.text_input("📚 Topic", value=st.session_state.topic,
                              placeholder="e.g. Graph Neural Networks")
        level = st.selectbox("📊 Depth Level", ["Simple", "Intermediate", "Research"],
                             index=["Simple", "Intermediate", "Research"].index(st.session_state.level))
        time_budget = st.text_input("⏰ Time Budget", value=st.session_state.time_budget,
                                    placeholder="e.g. 2 weeks, 2 hours/day")
        preference = st.text_input("🎯 Learning Preference", value=st.session_state.preference,
                                   placeholder="e.g. Highly intuitive and visual")

        st.markdown("</div>", unsafe_allow_html=True)

        submitted = st.button("✨ Generate Prerequisites", use_container_width=True)

        if submitted:
            if not topic or not time_budget or not preference:
                st.error("Please fill in all fields.")
                return

            st.session_state.topic = topic
            st.session_state.level = level
            st.session_state.time_budget = time_budget
            st.session_state.preference = preference

            with st.spinner("🔮 Analyzing prerequisites with AI..."):
                try:
                    resp = requests.post(
                        f"{API_BASE}/api/prerequisites",
                        json={
                            "topic": topic, "level": level,
                            "time_budget": time_budget, "preference": preference,
                        },
                        timeout=60,
                    )
                    resp.raise_for_status()
                    st.session_state.prerequisites = resp.json()["prerequisites"]
                    st.session_state.screen = "prereqs"
                    st.rerun()
                except requests.exceptions.ConnectionError:
                    st.error("❌ Cannot reach the backend. Make sure `uvicorn backend:app --reload --port 8000` is running.")
                except Exception as e:
                    st.error(f"❌ Error: {e}")


# ══════════════════════════════════════════════
# SCREEN: Prerequisites Checklist
# ══════════════════════════════════════════════
def render_prereqs():
    col = centered(580)
    with col:
        st.markdown('<p class="hero-title">📋 Prerequisites Check</p>', unsafe_allow_html=True)
        st.markdown(
            f'<p class="hero-sub">Check the skills you already know for <strong>{st.session_state.topic}</strong></p>',
            unsafe_allow_html=True,
        )

        # st.markdown('<div class="glass-card">', unsafe_allow_html=True)

        known = {}
        for i, prereq in enumerate(st.session_state.prerequisites):
            known[i] = st.checkbox(prereq, key=f"prereq_{i}")

        st.markdown("</div>", unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        with c1:
            if st.button("← Back", use_container_width=True):
                st.session_state.screen = "form"
                st.rerun()
        with c2:
            if st.button("🚀 Build My Roadmap", use_container_width=True):
                missing = [
                    st.session_state.prerequisites[i]
                    for i, is_known in known.items()
                    if not is_known
                ]
                with st.spinner("🧠 Generating your personalized roadmap..."):
                    try:
                        resp = requests.post(
                            f"{API_BASE}/api/generate-course",
                            json={
                                "topic": st.session_state.topic,
                                "level": st.session_state.level,
                                "time_budget": st.session_state.time_budget,
                                "preference": st.session_state.preference,
                                "missing_prerequisites": missing,
                            },
                            timeout=60,
                        )
                        resp.raise_for_status()
                        st.session_state.roadmap = resp.json()
                        st.session_state.completion_cache = {
                            i: False for i in range(len(resp.json()["subtopics"]))
                        }
                        st.session_state.screen = "roadmap"
                        st.rerun()
                    except requests.exceptions.ConnectionError:
                        st.error("❌ Cannot reach the backend.")
                    except Exception as e:
                        st.error(f"❌ Error: {e}")


# ══════════════════════════════════════════════
# SCREEN: Roadmap + Chat
# ══════════════════════════════════════════════
def _difficulty_badge(diff: str) -> str:
    css = {"easy": "badge-easy", "medium": "badge-medium", "hard": "badge-hard"}.get(diff, "badge-concept")
    return f'<span class="badge {css}">{diff}</span>'


def _type_badge(t: str) -> str:
    icons = {"video": "🎬", "book": "📖", "paper": "📄", "course": "🎓", "article": "📝"}
    return f'<span class="badge badge-type">{icons.get(t, "🔗")} {t}</span>'


def _render_resource_links(resource: dict, subtopic_idx: int, resource_idx: int):
    links = resource.get("links", [])
    r_type = resource.get("type", "")
    r_title = resource.get("title", "")
    r_author = resource.get("author", "")
    r_detail = resource.get("detail", "")
    r_rationale = resource.get("rationale", "")

    type_html = _type_badge(r_type)

    link_count = len(links)
    count_badge = (
        f'<span class="link-count-badge">{link_count} link{"s" if link_count != 1 else ""}</span>'
        if link_count > 0
        else '<span class="link-count-badge" style="background:rgba(248,113,113,0.15);color:#f87171;">no links found</span>'
    )

    header_html = f"""<div class="resource-card">
        {type_html} <strong>{r_title}</strong> {count_badge}
        <br><small style="color:#888">by {r_author} · {r_detail}</small>
        <br><small style="color:#6d5cff">{r_rationale}</small>
    </div>"""
    st.markdown(header_html, unsafe_allow_html=True)

    if links:
        with st.popover(f"🔗 View all {link_count} link{'s' if link_count != 1 else ''}"):
            for link in links:
                link_url = link.get("url", "#")
                link_title = link.get("title", link_url)
                link_snippet = link.get("snippet", "")

                link_html = f"""<div class="link-item">
                    <a href="{link_url}" target="_blank">{link_title}</a>
                    <br><small style="color:#6a6a80;word-break:break-all;">{link_url}</small>"""
                if link_snippet:
                    link_html += f'<div class="link-snippet">{link_snippet}</div>'
                link_html += "</div>"
                st.markdown(link_html, unsafe_allow_html=True)

def render_roadmap():
    roadmap = st.session_state.roadmap
    if not roadmap:
        st.session_state.screen = "form"
        st.rerun()
        return

    col = centered(780)
    with col:
        st.markdown(f'<p class="hero-title">{roadmap["course_title"]}</p>', unsafe_allow_html=True)
        st.markdown(f'<p class="hero-sub">{roadmap["course_description"]}</p>', unsafe_allow_html=True)

        # Progress bar
        total = len(roadmap["subtopics"])
        done = sum(1 for v in st.session_state.completion_cache.values() if v)
        pct = done / total if total else 0
        st.progress(pct, text=f"✅ {done}/{total} completed")

        # Back button
        if st.button("← Start Over"):
            st.session_state.screen = "form"
            st.session_state.roadmap = None
            st.session_state.chat_history = []
            st.rerun()

        st.markdown("---")

        # Subtopics timeline
        for i, sub in enumerate(roadmap["subtopics"]):
            cache_key = i
            is_done = st.session_state.completion_cache.get(cache_key, False)

            with st.expander(f"{'✅' if is_done else '⬡'} {sub['title']}  —  ⏱ {sub['estimated_minutes']} min", expanded=False):
                # Mark complete toggle
                completed = st.checkbox("Mark as completed", value=is_done, key=f"done_{i}")
                if completed != is_done:
                    st.session_state.completion_cache[cache_key] = completed
                    st.rerun()

                st.markdown(f"**{sub['description']}**")

                # Key concepts
                concepts_html = " ".join(
                    f'<span class="badge badge-concept">{c}</span>' for c in sub.get("key_concepts", [])
                )
                st.markdown(f"**Key Concepts:** {concepts_html}", unsafe_allow_html=True)

                # Practice
                practice = sub.get("practice", {})
                if practice:
                    diff_html = _difficulty_badge(practice.get("difficulty", ""))
                    st.markdown(f"**Practice:** {diff_html}", unsafe_allow_html=True)
                    st.markdown(f"_{practice.get('description', '')}_")

                # Resources with expandable link lists
                resources = sub.get("resources", [])
                if resources:
                    # Count total links across all resources for this subtopic
                    total_links = sum(len(r.get("links", [])) for r in resources)
                    st.markdown(
                        f'**Resources** <span class="link-count-badge">{total_links} total links</span>',
                        unsafe_allow_html=True,
                    )
                    for ri, r in enumerate(resources):
                        _render_resource_links(r, i, ri)

                # Quick ask button
                if st.button(f"💬 Ask about this", key=f"ask_{i}"):
                    st.session_state.chat_subtopic = sub["title"]

        # ── Chat Panel ──
        st.markdown("---")
        st.markdown('<p class="section-title">💬 Ask the AI Tutor</p>', unsafe_allow_html=True)

        subtopic_options = [s["title"] for s in roadmap["subtopics"]]
        default_idx = 0
        if st.session_state.chat_subtopic in subtopic_options:
            default_idx = subtopic_options.index(st.session_state.chat_subtopic)

        chat_context = st.selectbox("Context subtopic", subtopic_options, index=default_idx, key="chat_ctx_select")

        # Show chat history
        for msg in st.session_state.chat_history:
            with st.chat_message(msg["role"]):
                st.markdown(msg["content"])

        # Chat input
        user_q = st.chat_input("Ask a question about this subtopic...")
        if user_q:
            st.session_state.chat_history.append({"role": "user", "content": user_q})
            with st.chat_message("user"):
                st.markdown(user_q)

            with st.chat_message("assistant"):
                with st.spinner("Thinking..."):
                    try:
                        resp = requests.post(
                            f"{API_BASE}/api/chat",
                            json={
                                "question": user_q,
                                "subtopic_title": chat_context,
                                "preference": st.session_state.preference,
                            },
                            timeout=60,
                        )
                        resp.raise_for_status()
                        answer = resp.json()["answer"]
                    except Exception:
                        answer = "⚠️ Could not reach the AI tutor. Check the backend."
                st.markdown(answer)
                st.session_state.chat_history.append({"role": "assistant", "content": answer})


# ══════════════════════════════════════════════
# Router
# ══════════════════════════════════════════════
screen = st.session_state.screen
if screen == "form":
    render_form()
elif screen == "prereqs":
    render_prereqs()
elif screen == "roadmap":
    render_roadmap()
