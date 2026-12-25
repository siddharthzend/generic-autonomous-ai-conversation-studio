from __future__ import annotations

import json
import io
from datetime import datetime
import html
import streamlit as st

from agents.personality_builder import (
    AgentConfig,
    ConversationConfig,
    DISCUSSION_STYLES,
    STYLE_PERSONALITY_PRESETS,
)
from config.settings import Settings
from monitoring.quality_monitor import QualityMonitor
from orchestration.controller import ConversationController
from services.model_registry import MODEL_REGISTRY
from services.configuration_import import (
    import_configuration,
    template_csv,
    template_excel,
)
from services.tts_service import TTSService
from storage.database import ConversationDatabase
from storage.mysql_repository import UserInputRepository


OFFENSIVE_TERMS = (
    "bewakoof", "chutiya", "bhosdike", "bhosdi", "madarchod", "mc",
    "bc", "randi", "harami", "kamina", "ullu", "idiot", "stupid",
    "dumb", "bloody fool", "shut up", "nonsense", "bakchod",
)


def is_abusive(text: str) -> bool:
    normalized = " " + str(text).lower() + " "
    for term in OFFENSIVE_TERMS:
        if f" {term} " in normalized or normalized.strip().startswith(term):
            return True
    return False


MESSENGER_CSS = """
<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
<style>
.block-container { max-width: 1400px !important; padding-top: 1.2rem; }
[data-testid="stAppViewContainer"] { background: #eef2f7; }
[data-testid="stHeader"] { background: rgba(238,242,247,0.92); }
[data-testid="stMainBlockContainer"] { background: transparent; }
.stApp, [data-testid="stAppViewContainer"] { color: #172033; }
.stMarkdown, .stText, p, h1, h2, h3, label, span { color: #172033 !important; }
.card, .card-body, .card-title, .card-text { color: #172033 !important; background: #ffffff; }
.card { min-height: 220px; }
.mode-title { color: #172033 !important; font-size: 28px; font-weight: 700; }
.mode-description { color: #475569 !important; font-size: 16px; }
.mode-card-button button {
    min-height: 220px !important;
    width: 100% !important;
    white-space: pre-line !important;
    font-size: 22px !important;
    font-weight: 700 !important;
    color: #172033 !important;
    background: #ffffff !important;
    border: 1px solid #dbe3ef !important;
    border-radius: 16px !important;
    box-shadow: 0 8px 24px rgba(27,39,62,0.10) !important;
}
.stChatMessage {
    border-radius: 18px;
    margin: 6px 0;
    max-width: 78%;
    box-shadow: 0 2px 10px rgba(27,39,62,0.08);
    background: #ffffff;
    border: 2px solid transparent;
}
.stChatMessage:has([data-testid="stChatMessageAvatarUser"]) {
    margin-left: auto;
    background: #dff2ff;
}
.stChatMessage:has([data-testid="stChatMessageAvatarAssistant"]) {
    margin-right: auto;
    background: #ffffff;
}
.abusive-message {
    border: 3px solid #ef4444 !important;
    background: #fff1f2 !important;
}
.abusive-badge {
    display: inline-block;
    color: #b91c1c;
    background: #fee2e2;
    border: 1px solid #ef4444;
    border-radius: 999px;
    padding: 2px 8px;
    font-size: 12px;
    font-weight: 700;
    margin-bottom: 4px;
}
.messenger-row { display: flex; width: 100%; margin: 5px 0; }
.messenger-row.agent-b { justify-content: flex-end; }
.messenger-bubble {
    max-width: 72%;
    min-width: 220px;
    border: 2px solid #dbe3ef;
    border-radius: 18px;
    background: #ffffff;
    box-shadow: 0 2px 8px rgba(27,39,62,0.10);
    padding: 9px 12px;
    color: #172033;
}
.messenger-bubble.agent-b {
    background: #dff2ff;
    border-color: #b8dff5;
}
.messenger-bubble.abusive-message { border: 3px solid #ef4444; background: #fff1f2; }
.messenger-meta { color: #667085; font-size: 12px; margin-bottom: 3px; }
.messenger-text { white-space: pre-wrap; word-break: break-word; }
[data-testid="stChatInput"] { border-radius: 18px; }
[data-testid="stButton"] button {
    min-height: 220px !important;
    width: 100% !important;
    white-space: pre-line !important;
    font-size: 20px !important;
    font-weight: 700 !important;
    color: #172033 !important;
    background: #ffffff !important;
    border: 1px solid #dbe3ef !important;
    border-radius: 16px !important;
    box-shadow: 0 8px 24px rgba(27,39,62,0.10) !important;
}
</style>
"""


def agent_fields(prefix: str, default: AgentConfig) -> AgentConfig:
    st.subheader(f"Agent {prefix[-1].upper()} Configuration")
    name = st.text_input("Agent Name", default.name, key=f"{prefix}_name")
    profession = st.text_input("Profession / Role", default.profession, key=f"{prefix}_profession")
    age = st.number_input("Age", 0, 150, default.age, key=f"{prefix}_age")
    gender = st.text_input("Gender (optional)", default.gender, key=f"{prefix}_gender")
    background = st.text_area("Background", default.background, height=100, key=f"{prefix}_background")
    knowledge = st.selectbox(
        "Knowledge Level",
        ["Beginner", "General", "Intermediate", "Advanced", "Expert", "Specialist"],
        index=max(0, ["Beginner", "General", "Intermediate", "Advanced", "Expert", "Specialist"].index(default.knowledge_level))
        if default.knowledge_level in ["Beginner", "General", "Intermediate", "Advanced", "Expert", "Specialist"]
        else 1,
        key=f"{prefix}_knowledge",
    )
    language = st.text_input("Language", default.language, key=f"{prefix}_language")
    beliefs = st.text_area("Beliefs or viewpoints (optional)", default.beliefs, height=100, key=f"{prefix}_beliefs")
    special = st.text_area("Special Instructions", default.special_instructions, height=100, key=f"{prefix}_special")
    model_ids = list(MODEL_REGISTRY)
    model_index = model_ids.index(default.model) if default.model in model_ids else 0
    model = st.selectbox("AI Model", model_ids, index=model_index, key=f"{prefix}_model")
    voice = st.text_input("Voice Selection", default.voice, key=f"{prefix}_voice")
    return AgentConfig(
        name=name,
        profession=profession,
        age=int(age),
        gender=gender,
        background=background,
        personality_traits=default.personality_traits,
        knowledge_level=knowledge,
        communication_style=default.communication_style,
        language=language,
        attitude=default.attitude,
        beliefs=beliefs,
        special_instructions=special,
        model=model,
        voice=voice,
    )


def ensure_state(db: ConversationDatabase) -> None:
    if "agent_a" not in st.session_state:
        st.session_state.agent_a = AgentConfig(
            name="Agent A",
            profession="Constructive Critical Thinker",
            age=25,
            personality_traits="Analytical, calm, decisive, solution-focused",
            knowledge_level="General",
            communication_style="Fast, direct, respectful Hinglish",
            attitude="Constructive and focused",
            special_instructions="Keep every reply to 30 words maximum. Challenge weak assumptions and move toward the best conclusion.",
        )
    if "agent_b" not in st.session_state:
        st.session_state.agent_b = AgentConfig(
            name="Agent B",
            profession="Constructive Research Challenger",
            age=24,
            personality_traits="Evidence-minded, patient, skeptical, solution-focused",
            knowledge_level="General",
            communication_style="Fast, direct, respectful Hinglish",
            attitude="Constructive and focused",
            special_instructions="Keep every reply to 30 words maximum. Add missing evidence or practical options, and converge quickly.",
            model="gemini-3.8-flash",
        )
    if "conversation" not in st.session_state:
        st.session_state.conversation = ConversationConfig()
    if "controller" not in st.session_state:
        st.session_state.controller = None
    if "session_id" not in st.session_state:
        st.session_state.session_id = None
    if "muted" not in st.session_state:
        st.session_state.muted = True
    if "tts" not in st.session_state:
        st.session_state.tts = TTSService(enabled=not st.session_state.muted)
    if "last_audio_message" not in st.session_state:
        st.session_state.last_audio_message = None
    if "errors" not in st.session_state:
        st.session_state.errors = []
    if "uploaded_document" not in st.session_state:
        st.session_state.uploaded_document = None


def callback_update(db: ConversationDatabase):
    def update(payload: dict) -> None:
        return None

    return update


def callback_error(message: str) -> None:
    return None


def export_payload(db: ConversationDatabase, session_id: str) -> dict:
    return db.get_session(session_id) or {}


@st.fragment(run_every=0.5)
def live_snapshot(db: ConversationDatabase, session_id: str) -> None:
    session = db.get_session(session_id)
    if not session:
        return
    messages = session["messages"]
    st.caption(
        f"Live refresh · status={session['status']} · messages={len(messages)} · "
        f"activity={session['current_speaker'] or 'idle'}"
    )
    if messages:
        latest = messages[-1]
        st.markdown(f"**Latest: {latest['speaker']}**")
        st.write(latest["content"])
    if session["last_error"]:
        st.error(session["last_error"])


def _legacy_main() -> None:
    st.markdown(MESSENGER_CSS, unsafe_allow_html=True)
    settings = Settings()
    db = ConversationDatabase(settings.database_path)
    recovered = db.recover_stale_running_sessions()
    ensure_state(db)
    if recovered:
        st.warning(
            f"{recovered} inactive session(s) were stopped safely. "
            "Press START to create a fresh live session."
        )

    st.title("GENERIC AUTONOMOUS AI CONVERSATION STUDIO")
    st.caption("Observer-controlled local AI-to-AI conversations")

    active_session_id = st.session_state.session_id
    active_session = db.get_session(active_session_id) if active_session_id else None
    if active_session:
        live_container = st.container(border=True)
        with live_container:
            st.markdown("### ▶ Live Conversation Status")
            live1, live2, live3, live4 = st.columns(4)
            live1.metric("Status", active_session["status"].upper())
            live2.metric("Messages", len(active_session["messages"]))
            live3.metric(
                "Tokens",
                active_session["total_input_tokens"]
                + active_session["total_output_tokens"],
            )
            live4.metric("Cost", f'${active_session["estimated_cost"]:.6f}')
            if active_session["status"] == "running":
                st.status(
                    active_session["current_speaker"]
                    or "Conversation running",
                    state="running",
                    expanded=True,
                )
            elif active_session["last_error"]:
                st.error(active_session["last_error"])

    st.subheader("Import Agent A and Agent B from CSV or Excel")
    template_col, excel_col, upload_col = st.columns([1, 1, 2])
    with template_col:
        st.download_button(
            "Download CSV template",
            template_csv(),
            file_name="agent-conversation-template.csv",
            mime="text/csv",
        )
    with excel_col:
        st.download_button(
            "Download Excel template",
            template_excel(),
            file_name="agent-conversation-template.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
    with upload_col:
        uploaded = st.file_uploader(
            "Upload completed template",
            type=["csv", "xlsx"],
            key="configuration_uploader",
        )
        if uploaded is not None and st.button("Import configuration", type="primary"):
            try:
                agent_a, agent_b, conversation = import_configuration(
                    uploaded, uploaded.name
                )
            except ValueError as exc:
                st.error(str(exc))
            else:
                st.session_state.agent_a = agent_a
                st.session_state.agent_b = agent_b
                st.session_state.conversation = conversation
                for key in list(st.session_state):
                    if key.startswith(("a_", "b_", "configuration_uploader")):
                        del st.session_state[key]
                st.success("Agent A, Agent B, and conversation starter imported.")
                st.rerun()

    st.sidebar.header("API and Budget")
    st.sidebar.write("Google API key: " + ("configured" if settings.google_api_key else "missing"))
    st.sidebar.metric("Session budget", f"${settings.session_budget_usd:.2f}")
    st.sidebar.metric("Daily budget", f"${settings.daily_budget_usd:.2f}")
    st.sidebar.subheader("Personality Presets")
    preset_name = st.sidebar.text_input("Preset name")
    if st.sidebar.button("Save current A/B preset"):
        db.save_preset(
            preset_name or f"Preset {len(db.list_presets()) + 1}",
            {
                "agent_a": st.session_state.agent_a.model_dump(),
                "agent_b": st.session_state.agent_b.model_dump(),
            },
        )
        st.sidebar.success("Preset saved")
    presets = db.list_presets()
    for preset in presets:
        if st.sidebar.button(f"Load {preset['name']}", key=f"preset-{preset['id']}"):
            st.session_state.agent_a = AgentConfig(**preset["configuration"]["agent_a"])
            st.session_state.agent_b = AgentConfig(**preset["configuration"]["agent_b"])
            st.rerun()

    tab_setup, tab_history = st.tabs(["Live Studio", "Previous Sessions"])

    with tab_setup:
        left, right = st.columns([1, 1])
        with left:
            st.session_state.agent_a = agent_fields("a", st.session_state.agent_a)
        with right:
            st.session_state.agent_b = agent_fields("b", st.session_state.agent_b)

        st.subheader("CONVERSATION STARTER")
        c1, c2 = st.columns(2)
        with c1:
            topic = st.text_input("Initial topic", st.session_state.conversation.topic)
            opening_question = st.text_area(
                "Opening question",
                st.session_state.conversation.opening_question,
                height=100,
            )
            opening_statement = st.text_area(
                "Opening statement",
                st.session_state.conversation.opening_statement,
                height=100,
            )
        with c2:
            objective = st.text_input("Discussion objective", st.session_state.conversation.objective)
            scenario = st.text_area("Context or scenario", st.session_state.conversation.scenario, height=100)
            additional = st.text_area(
                "Additional instructions",
                st.session_state.conversation.additional_instructions,
                height=100,
            )
        auto_opening = st.checkbox(
            "AUTO-GENERATE OPENING QUESTION",
            value=st.session_state.conversation.auto_generate_opening,
        )
        st.session_state.conversation = ConversationConfig(
            topic=topic,
            opening_question=opening_question,
            opening_statement=opening_statement,
            objective=objective,
            scenario=scenario,
            additional_instructions=additional,
            auto_generate_opening=auto_opening,
        )

        st.subheader("Conversation Controls")
        control1, control2, control3, control4, control5 = st.columns(5)
        with control1:
            if st.button("START", type="primary", use_container_width=True):
                if st.session_state.controller:
                    st.session_state.controller.stop()
                st.session_state.errors.clear()
                controller = ConversationController(
                    settings,
                    db,
                    st.session_state.agent_a,
                    st.session_state.agent_b,
                    st.session_state.conversation,
                    callback_update(db),
                    callback_error,
                    st.session_state.discussion_mode,
                    st.session_state.uploaded_document.get("bytes") if st.session_state.uploaded_document else None,
                    st.session_state.uploaded_document.get("mime") if st.session_state.uploaded_document else "",
                )
                st.session_state.controller = controller
                st.session_state.session_id = controller.start()
                st.success(
                    f"START successful. Session {controller.session_id[:8]} is live. "
                    "Agent A's opening is already displayed below."
                )
        with control2:
            if st.button("PAUSE", use_container_width=True) and st.session_state.controller:
                st.session_state.controller.pause()
        with control3:
            if st.button("RESUME", use_container_width=True) and st.session_state.controller:
                st.session_state.controller.resume()
        with control4:
            if st.button("STOP BOTH AGENTS", use_container_width=True) and st.session_state.controller:
                st.session_state.controller.stop()
        with control5:
            if st.button("NEW CONVERSATION", use_container_width=True):
                if st.session_state.controller:
                    st.session_state.controller.stop()
                st.session_state.controller = None
                st.session_state.session_id = None
                st.session_state.agent_a = AgentConfig(
                    name="Agent A",
                    profession="Constructive Critical Thinker",
                    age=25,
                    personality_traits="Analytical, calm, decisive, solution-focused",
                    knowledge_level="General",
                    communication_style="Fast, direct, respectful Hinglish",
                    attitude="Constructive and focused",
                    special_instructions="Keep every reply to 30 words maximum. Challenge weak assumptions and move toward the best conclusion.",
                )
                st.session_state.agent_b = AgentConfig(
                    name="Agent B",
                    profession="Constructive Research Challenger",
                    age=24,
                    personality_traits="Evidence-minded, patient, skeptical, solution-focused",
                    knowledge_level="General",
                    communication_style="Fast, direct, respectful Hinglish",
                    attitude="Constructive and focused",
                    special_instructions="Keep every reply to 30 words maximum. Add missing evidence or practical options, and converge quickly.",
                    model="gemini-3.8-flash",
                )
                st.session_state.conversation = ConversationConfig(
                    additional_instructions="All replies must be maximum 30 words. Use constructive, solution-focused Hinglish."
                )
                st.rerun()

        extra1, extra2, extra3 = st.columns(3)
        with extra1:
            muted = st.toggle("MUTE AUDIO", value=st.session_state.muted)
            if muted != st.session_state.muted:
                st.session_state.muted = muted
                st.session_state.tts = TTSService(enabled=not muted)
        with extra2:
            if st.button("Bookmark latest message"):
                if st.session_state.session_id:
                    messages = db.get_messages(st.session_state.session_id)
                    if messages:
                        db.set_bookmark(messages[-1]["id"], True)
        with extra3:
            if st.session_state.session_id:
                payload = export_payload(db, st.session_state.session_id)
                st.download_button(
                    "EXPORT JSON",
                    json.dumps(payload, indent=2),
                    file_name=f"conversation-{st.session_state.session_id[:8]}.json",
                    mime="application/json",
                )
                txt_lines = [
                    f"{message['speaker']} ({message['timestamp']}): {message['content']}"
                    for message in db.get_messages(st.session_state.session_id)
                ]
                st.download_button(
                    "EXPORT TXT",
                    "\n\n".join(txt_lines),
                    file_name=f"conversation-{st.session_state.session_id[:8]}.txt",
                    mime="text/plain",
                )

        st.subheader("Conversation Screen")
        if st.session_state.session_id:
            live_snapshot(db, st.session_state.session_id)
            if st.button("Refresh complete screen"):
                st.rerun()
        if st.session_state.errors:
            st.error(" ".join(st.session_state.errors[-3:]))

        session_id = st.session_state.session_id
        messages = db.get_messages(session_id) if session_id else []
        session = db.get_session(session_id) if session_id else None

        if session:
            metric1, metric2, metric3, metric4 = st.columns(4)
            status = session["status"]
            metric1.metric("Status", status.upper())
            metric2.metric(
                "Messages",
                len(messages),
            )
            metric3.metric(
                "Input / Output Tokens",
                f'{session["total_input_tokens"]} / {session["total_output_tokens"]}',
            )
            metric4.metric("Estimated cost", f'${session["estimated_cost"]:.6f}')

            if status == "running":
                activity = session["current_speaker"] or "Conversation is active"
                st.success(f"● LIVE — {activity}")
                st.progress(
                    0.15 if not messages else min(0.9, 0.15 + len(messages) * 0.08),
                    text="Background generation is active. Gemini responses may take 10–30 seconds.",
                )
            elif status == "paused":
                st.warning("Paused — no new Gemini requests will be sent. Press RESUME to continue.")
            elif status == "stopped":
                st.info("Stopped — the session is preserved and no further requests are being sent.")
            elif status == "budget_limit":
                st.warning("Stopped automatically at the configured spending limit.")
            elif status == "error":
                st.error("Conversation stopped because an error occurred. Details are shown below.")

            with st.expander("Live activity details", expanded=True):
                st.write(
                    {
                        "session_id": session["id"],
                        "current_activity": session["current_speaker"] or "Idle",
                        "last_update_utc": session["updated_at"],
                        "last_message": messages[-1]["speaker"] if messages else "None yet",
                        "thread_state": "Running" if status == "running" else status,
                    }
                )
            if session["last_error"]:
                st.error(session["last_error"])
            created = datetime.fromisoformat(session["created_at"])
            st.caption(
                f"Session duration: "
                f"{str(datetime.now(created.tzinfo) - created).split('.')[0]}"
            )

        if not messages and not session:
            st.info("Ready. Import a configuration or fill the agents, then press START.")
        elif not messages and session:
            if session["status"] == "running":
                st.status("Session started. Gemini is preparing the first response.", state="running")
            elif session["status"] != "error":
                st.info(f"Session is {session['status']}.")
        for message in messages:
            abusive = is_abusive(message["content"])
            align_class = "" if message["speaker"] == "Agent A" else " agent-b"
            bubble_class = "agent-b" if message["speaker"] == "Agent B" else ""
            abusive_class = " abusive-message" if abusive else ""
            abusive_badge = '<span class="abusive-badge">OFFENSIVE / ABUSIVE</span><br>' if abusive else ""
            body = html.escape(str(message["content"])).replace("\n", "<br>")
            meta = html.escape(f"{message['speaker']} · {message['timestamp']}")
            st.markdown(
                f'<div class="messenger-row{align_class}">'
                f'<div class="messenger-bubble {bubble_class}{abusive_class}">'
                f'{abusive_badge}<div class="messenger-meta">{meta}</div>'
                f'<div class="messenger-text">{body}</div></div></div>',
                unsafe_allow_html=True,
            )
            bookmarked = bool(message["bookmarked"])
            if st.button(
                "Remove bookmark" if bookmarked else "Bookmark",
                key=f"bookmark-{message['id']}",
            ):
                db.set_bookmark(message["id"], not bookmarked)
                st.rerun()

        if messages and not st.session_state.muted:
            latest = messages[-1]
            if st.session_state.last_audio_message != latest["id"]:
                voice_hint = (
                    st.session_state.agent_a.voice
                    if latest["speaker"] == "Agent A"
                    else st.session_state.agent_b.voice
                )
                audio = st.session_state.tts.synthesize(latest["content"], voice_hint)
                st.session_state.last_audio_message = latest["id"]
                if audio:
                    st.audio(audio, format="audio/wav", autoplay=True)

        quality = QualityMonitor().evaluate(messages)
        st.subheader("Conversation Quality Monitor")
        q1, q2, q3, q4 = st.columns(4)
        q1.metric("Repetition", f'{quality["repetition"]}/100')
        q2.metric("Relevance", f'{quality["relevance"]}/100')
        q3.metric("Depth", f'{quality["depth"]}/100')
        q4.metric("Diversity", f'{quality["diversity"]}/100')

        if session_id:
            discoveries = db.list_discoveries(session_id)
            if discoveries:
                st.subheader("Intelligent Discovery")
                for item in discoveries:
                    st.markdown(f"**{item['topic']}** — {item['description']} · {item['timestamp']}")

    with tab_history:
        st.subheader("Previous Sessions")
        sessions = db.list_sessions()
        if not sessions:
            st.info("No previous sessions.")
        for session in sessions:
            with st.expander(f'{session["id"][:8]} · {session["status"]} · {session["created_at"]}'):
                st.json(session["configuration"])
                col_load, col_export = st.columns(2)
                with col_load:
                    if st.button("Open / Duplicate", key=f"load-{session['id']}"):
                        full = db.get_session(session["id"])
                        if full:
                            st.session_state.agent_a = AgentConfig(**full["configuration"]["agent_a"])
                            st.session_state.agent_b = AgentConfig(**full["configuration"]["agent_b"])
                            st.session_state.conversation = ConversationConfig(**full["configuration"]["conversation"])
                            st.rerun()
                with col_export:
                    full = db.get_session(session["id"]) or {}
                    st.download_button(
                        "Export JSON",
                        json.dumps(full, indent=2),
                        file_name=f'conversation-{session["id"][:8]}.json',
                        mime="application/json",
                        key=f"export-{session['id']}",
                    )


def extract_document(uploaded) -> str:
    if uploaded is None:
        return ""
    name = uploaded.name.lower()
    data = uploaded.getvalue()
    if name.endswith(".txt") or name.endswith(".md"):
        return data.decode("utf-8-sig", errors="replace")
    if name.endswith(".pdf"):
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(data))
            return "\n".join(page.extract_text() or "" for page in reader.pages)
        except Exception as exc:
            st.warning(f"PDF extraction failed: {exc}")
            return ""
    if name.endswith(".docx"):
        try:
            from docx import Document

            document = Document(io.BytesIO(data))
            return "\n".join(paragraph.text for paragraph in document.paragraphs)
        except Exception as exc:
            st.warning(f"DOCX extraction failed: {exc}")
            return ""
    return ""


def apply_style_personality(style_key: str) -> None:
    preset = STYLE_PERSONALITY_PRESETS.get(
        style_key,
        STYLE_PERSONALITY_PRESETS["neutral_calm_sensible"],
    )
    st.session_state.agent_a = st.session_state.agent_a.model_copy(
        update={
            "personality_traits": preset["traits"],
            "communication_style": preset["communication"],
            "attitude": preset["attitude"],
        }
    )
    st.session_state.agent_b = st.session_state.agent_b.model_copy(
        update={
            "personality_traits": preset["traits"],
            "communication_style": preset["communication"],
            "attitude": preset["attitude"],
        }
    )
    for prefix in ("a", "b"):
        for field in ("traits", "style", "attitude"):
            st.session_state.pop(f"{prefix}_{field}", None)


def discussion_style_radio() -> str:
    labels = [spec["label"] for spec in DISCUSSION_STYLES.values()]
    current_label = DISCUSSION_STYLES.get(
        st.session_state.conversation.discussion_style,
        DISCUSSION_STYLES["neutral_calm_sensible"],
    )["label"]
    selected = st.radio(
        "Discussion style",
        labels,
        index=labels.index(current_label),
        key="discussion_style_radio",
    )
    for style_key, spec in DISCUSSION_STYLES.items():
        if spec["label"] == selected:
            if st.session_state.conversation.discussion_style != style_key:
                apply_style_personality(style_key)
                st.session_state.conversation = st.session_state.conversation.model_copy(
                    update={"discussion_style": style_key}
                )
            return style_key
    return "neutral_calm_sensible"


@st.fragment(run_every=0.5)
def render_messenger(db: ConversationDatabase, session_id: str) -> None:
    session = db.get_session(session_id)
    messages = session["messages"] if session else []
    st.markdown('<div class="messenger-chat">', unsafe_allow_html=True)
    if not messages:
        st.info("Starting the conversation...")
    for message in messages:
        abusive = is_abusive(message["content"])
        align_class = "" if message["speaker"] == "Agent A" else " agent-b"
        bubble_class = "agent-b" if message["speaker"] == "Agent B" else ""
        abusive_class = " abusive-message" if abusive else ""
        abusive_badge = '<span class="abusive-badge">OFFENSIVE / ABUSIVE</span><br>' if abusive else ""
        body = html.escape(str(message["content"])).replace("\n", "<br>")
        meta = html.escape(f"{message['speaker']} · {message['timestamp']}")
        st.markdown(
            f'<div class="messenger-row{align_class}">'
            f'<div class="messenger-bubble {bubble_class}{abusive_class}">'
            f'{abusive_badge}<div class="messenger-meta">{meta}</div>'
            f'<div class="messenger-text">{body}</div></div></div>',
            unsafe_allow_html=True,
        )
    st.markdown("</div>", unsafe_allow_html=True)


def render_controls(db: ConversationDatabase, settings: Settings) -> None:
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        if st.button("▶ START", key="split-start", type="primary", use_container_width=True):
            if st.session_state.controller:
                st.session_state.controller.stop()
            st.session_state.errors.clear()
            controller = ConversationController(
                settings,
                db,
                st.session_state.agent_a,
                st.session_state.agent_b,
                st.session_state.conversation,
                callback_update(db),
                callback_error,
                st.session_state.discussion_mode,
                st.session_state.uploaded_document.get("bytes") if st.session_state.uploaded_document else None,
                st.session_state.uploaded_document.get("mime") if st.session_state.uploaded_document else "",
            )
            st.session_state.controller = controller
            st.session_state.session_id = controller.start()
            st.success("Session started")
            st.rerun()
    with c2:
        if st.button("Ⅱ PAUSE", key="split-pause", use_container_width=True):
            if st.session_state.controller:
                st.session_state.controller.pause()
    with c3:
        if st.button("▶ RESUME", key="split-resume", use_container_width=True):
            if st.session_state.controller:
                st.session_state.controller.resume()
    with c4:
        if st.button("■ STOP", key="split-stop", use_container_width=True):
            if st.session_state.controller:
                st.session_state.controller.stop()


def main() -> None:
    st.markdown(MESSENGER_CSS, unsafe_allow_html=True)
    settings = Settings()
    db = ConversationDatabase(settings.database_path)
    db.recover_stale_running_sessions()
    ensure_state(db)

    if "discussion_mode" not in st.session_state:
        st.session_state.discussion_mode = None
    if "database_entries_page" not in st.session_state:
        st.session_state.database_entries_page = False

    if st.session_state.database_entries_page:
        st.markdown(
            '<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" '
            'rel="stylesheet">',
            unsafe_allow_html=True,
        )
        if st.button("← Back"):
            st.session_state.database_entries_page = False
            st.rerun()
        st.title("Database Entries")
        mysql = UserInputRepository(settings)
        entries = mysql.list_entries()
        if not entries:
            st.info("No MySQL user-input entries yet.")
        else:
            grid_rows = [
                {
                    "ID": row["id"],
                    "Session": row["session_id"],
                    "Mode": row["discussion_mode"],
                    "Style": row["discussion_style"],
                    "Topic": row["topic"],
                    "Document": row["document_name"],
                    "Objective": row["objective"],
                    "Created": str(row["created_at"]),
                }
                for row in entries
            ]
            st.dataframe(grid_rows, use_container_width=True, hide_index=True)

            selected_session = st.selectbox(
                "Open entry",
                [row["session_id"] for row in entries],
                format_func=lambda sid: next(
                    (
                        f"{row['created_at']} · {row['topic'] or row['document_name'] or row['session_id'][:8]}"
                        for row in entries
                        if row["session_id"] == sid
                    ),
                    sid,
                ),
            )
            selected = next(
                (row for row in entries if row["session_id"] == selected_session),
                None,
            )
            if selected:
                with st.expander("User input details", expanded=True):
                    st.json(
                        {
                            "opening_question": selected["opening_question"],
                            "objective": selected["objective"],
                            "scenario": selected["scenario"],
                            "additional_instructions": selected["additional_instructions"],
                            "expert_advice": selected["expert_advice"],
                            "revised_document_text": selected["revised_document_text"],
                        }
                    )
                original = mysql.get_document(selected_session, revised=False)
                revised = mysql.get_document(selected_session, revised=True)
                download1, download2 = st.columns(2)
                with download1:
                    if original:
                        st.download_button(
                            "Open/Download Original Document",
                            original["data"],
                            file_name=original["name"] or "original-document",
                            mime=original["mime"] or "application/octet-stream",
                            key=f"original-{selected_session}",
                        )
                with download2:
                    if revised:
                        st.download_button(
                            "Open/Download Revised Document",
                            revised["data"],
                            file_name=revised["name"] or "revised-document.docx",
                            mime=revised["mime"] or "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                            key=f"revised-{selected_session}",
                        )
        return

    if st.session_state.discussion_mode is None:
        st.markdown(
            '<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" '
            'rel="stylesheet">',
            unsafe_allow_html=True,
        )
        st.markdown(
            '<div class="container-fluid mt-4">'
            '<h2 class="text-center mb-4 mode-title">AI Conversation Studio</h2>'
            '</div>',
            unsafe_allow_html=True,
        )
        left, right = st.columns(2)
        with left:
            if st.button(
                "1. TOPIC DISCUSSION\n\nTopic or question based autonomous debate",
                key="mode-topic",
                use_container_width=True,
            ):
                st.session_state.discussion_mode = "topic"
                st.rerun()
        with right:
            if st.button(
                "2. DISCUSSION OVER DOCUMENT\n\nUpload a document and debate from its content",
                key="mode-document",
                use_container_width=True,
            ):
                st.session_state.discussion_mode = "document"
                st.rerun()
        st.write("")
        if st.button("Database Entries", key="open-database-grid", use_container_width=True):
            st.session_state.database_entries_page = True
            st.rerun()
        return

    st.markdown(
        '<link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" '
        'rel="stylesheet">',
        unsafe_allow_html=True,
    )
    st.markdown(
        "<style>"
        "[data-testid='stButton'] button {"
        "min-height:38px !important;font-size:14px !important;font-weight:600 !important;"
        "border-radius:8px !important;box-shadow:none !important;"
        "}"
        "</style>",
        unsafe_allow_html=True,
    )
    if st.button("← Change Mode", key="change-mode"):
        st.session_state.discussion_mode = None
        st.session_state.session_id = None
        st.rerun()

    left, right = st.columns([3, 7], gap="medium")
    with left:
        discussion_style = discussion_style_radio()
        if st.session_state.controller:
            st.session_state.controller.agent_a = st.session_state.agent_a
            st.session_state.controller.agent_b = st.session_state.agent_b
            st.session_state.controller.conversation = ConversationConfig(
                **{
                    **st.session_state.conversation.model_dump(),
                    "discussion_style": discussion_style,
                }
            )
        if st.session_state.discussion_mode == "topic":
            st.subheader("1. Topic Discussion")
            topic = st.text_area("Discussion topic", st.session_state.conversation.topic, height=100)
            opening = st.text_area(
                "Opening question",
                st.session_state.conversation.opening_question,
                height=100,
            )
            objective = st.text_area("Objective", st.session_state.conversation.objective, height=100)
            language = st.text_input("Language", st.session_state.agent_a.language)
            st.session_state.conversation = ConversationConfig(
                topic=topic,
                opening_question=opening,
                objective=objective,
                scenario=st.session_state.conversation.scenario,
                additional_instructions=(
                    "Keep every reply maximum 30 words."
                    f" Language: {language}"
                    f" Selected style: {DISCUSSION_STYLES[discussion_style]['label']}."
                ),
                auto_generate_opening=not bool(opening),
                discussion_style=discussion_style,
            )
        else:
            st.subheader("2. Discussion over Document")
            uploaded = st.file_uploader(
                "Browse document",
                type=["txt", "md", "pdf", "docx"],
                key="document-browser",
            )
            document_topic = st.text_input(
                "Topic",
                st.session_state.conversation.topic,
            )
            document_objective = st.text_area(
                "Objective",
                st.session_state.conversation.objective,
                height=140,
            )
            document_text = st.session_state.conversation.document_text
            document_name = st.session_state.conversation.document_name
            if uploaded is not None:
                document_text = extract_document(uploaded)
                document_name = uploaded.name
                st.session_state.uploaded_document = {
                    "name": uploaded.name,
                    "mime": uploaded.type or "application/octet-stream",
                    "bytes": uploaded.getvalue(),
                }
            st.session_state.conversation = ConversationConfig(
                topic=document_topic,
                opening_question=f"Based on the uploaded document, discuss: {document_objective or document_topic}",
                objective=document_objective,
                scenario=f"Analyze and debate document: {document_name}",
                additional_instructions=(
                    "Keep every reply maximum 30 words. "
                    f"Selected style: {DISCUSSION_STYLES[discussion_style]['label']}."
                    " Stay grounded in the uploaded document and clearly flag assumptions."
                ),
                document_name=document_name,
                document_text=document_text,
                discussion_style=discussion_style,
            )
            if document_text:
                st.caption(f"Loaded: {document_name} · {len(document_text)} characters")

        with st.expander("Agent settings"):
            st.session_state.agent_a = agent_fields("a", st.session_state.agent_a)
            st.session_state.agent_b = agent_fields("b", st.session_state.agent_b)
        render_controls(db, settings)

    with right:
        st.subheader("Live Discussion")
        session_id = st.session_state.session_id
        if session_id:
            render_messenger(db, session_id)
            session = db.get_session(session_id)
            if session:
                status1, status2, status3 = st.columns(3)
                status1.metric("Status", session["status"].upper())
                status2.metric("Messages", len(session["messages"]))
                status3.metric("Cost", f"${session['estimated_cost']:.6f}")
                if session["last_error"]:
                    st.error(session["last_error"])
        else:
            st.markdown(
                '<div class="d-flex align-items-center justify-content-center border rounded-4 '
                'bg-light text-secondary" style="height:420px;">'
                'Configure the left panel and press START'
                '</div>',
                unsafe_allow_html=True,
            )

