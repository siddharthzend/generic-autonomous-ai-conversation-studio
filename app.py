import streamlit as st

from dashboard.ui import main


st.set_page_config(
    page_title="Generic Autonomous AI Conversation Studio",
    page_icon="AI",
    layout="wide",
)

main()
