import streamlit as st

_CSS = """<style>
.banner {background:#1F3A93; color:white; padding:18px 24px; border-radius:8px;
         border-bottom:4px solid #F4A300; margin-bottom:24px;}
.banner h2 {margin:0; color:white;}
.banner p {margin:4px 0 0; opacity:.85; font-size:14px;}
</style>"""


def header(subtitle="One verification. Every service."):
    st.markdown(
        _CSS + f'<div class="banner"><h2>🏛️ Digital Governance Portal</h2><p>{subtitle}</p></div>',
        unsafe_allow_html=True,
    )


def footer():
    st.markdown("---")
    st.caption("Demo prototype built for a hackathon. Not an official government system.")


def go(view, **state):
    """Switch page (home / domain / apply) and remember choices like which scheme."""
    st.session_state.view = view
    for key, value in state.items():
        st.session_state[key] = value