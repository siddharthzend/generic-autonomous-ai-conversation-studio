from __future__ import annotations

import hmac
import os

import streamlit as st

from config.settings import Settings
from storage.mysql_repository import UserInputRepository


st.set_page_config(
    page_title="Private Database Records",
    page_icon="DB",
    layout="wide",
)

st.markdown(
    """
    <style>
    [data-testid="stSidebar"] { display: none; }
    .block-container { max-width: 1500px; }
    </style>
    """,
    unsafe_allow_html=True,
)

settings = Settings()
repository = UserInputRepository(settings)
configured_password = os.getenv("ADMIN_RECORDS_PASSWORD", "")
session_key = "records_authenticated"

if not configured_password:
    st.error("Records are locked: ADMIN_RECORDS_PASSWORD is not set.")
    st.stop()

if st.session_state.get(session_key) is not True:
    st.title("Private Records")
    password = st.text_input("Admin password", type="password")
    if password and hmac.compare_digest(password.encode(), configured_password.encode()):
        st.session_state[session_key] = True
        st.rerun()
    elif password:
        st.error("Invalid password")
    st.stop()

st.title("Database Records")

if repository.enabled:
    repository.initialize()
entries = repository.list_entries()
if not entries:
    st.info("No MySQL user-input records found.")
    st.stop()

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
    "Open record",
    [row["session_id"] for row in entries],
)
selected = next(
    (row for row in entries if row["session_id"] == selected_session),
    None,
)

if selected:
    with st.expander("Record details", expanded=True):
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

    original = repository.get_document(selected_session, revised=False)
    revised = repository.get_document(selected_session, revised=True)
    left, right = st.columns(2)
    with left:
        if original:
            st.download_button(
                "Open Original Document",
                original["data"],
                file_name=original["name"] or "original-document",
                mime=original["mime"] or "application/octet-stream",
                key=f"records-original-{selected_session}",
            )
    with right:
        if revised:
            st.download_button(
                "Open Revised Document",
                revised["data"],
                file_name=revised["name"] or "revised-document.docx",
                mime=revised["mime"]
                or "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                key=f"records-revised-{selected_session}",
            )
