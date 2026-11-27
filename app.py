import streamlit as st

import ui
from apply_page import show_apply
from officer_dashboard import show_officer_dashboard
from backend.schemes import DOCS, DOMAINS, SCHEMES

st.set_page_config(page_title="Digital Governance Portal", page_icon="🏛️", layout="wide")
ui.header()
st.button(
    "🏛️ Officer Dashboard",
    on_click=ui.go,
    args=("officer",)
)
st.session_state.setdefault("view", "home")


def show_home():
    s1, s2, s3 = st.columns(3)
    s1.info("**1. Choose a service**  \nBrowse by department")
    s2.info("**2. Upload documents**  \nDetails are read automatically")
    s3.info("**3. Instant decision**  \nChecked against the scheme rules")

    st.subheader("Browse services by department")
    keys = list(DOMAINS)
    for start in range(0, len(keys), 3):
        cols = st.columns(3)
        for col, key in zip(cols, keys[start:start + 3]):
            d = DOMAINS[key]
            count = sum(1 for s in SCHEMES.values() if s["domain"] == key)
            with col, st.container(border=True):
                st.markdown(f"### {d['icon']} {d['title']}")
                st.write(d["desc"])
                st.caption(f"{count} scheme{'s' if count != 1 else ''} available")
                st.button("Explore →", key=f"dom_{key}", on_click=ui.go,
                          args=("domain",), kwargs={"domain": key})


def show_domain(key):
    d = DOMAINS[key]
    st.button("← All services", on_click=ui.go, args=("home",))
    st.subheader(f"{d['icon']} {d['title']}")
    st.write(d["desc"])
    if d.get("govt_action"):
        st.info(f"**What the government does:** {d['govt_action']}")
    for sid, s in SCHEMES.items():
        if s["domain"] != key:
            continue
        with st.container(border=True):
            st.markdown(f"**{s['title']}**")
            st.write(s["summary"])
            if s.get("govt_action"):
                st.caption(f"Government action: {s['govt_action']}")
            st.caption("Eligibility: " + "  ·  ".join(r["msg"] for r in s["rules"]))
            st.caption(f"Status: {s.get('status', 'Active')}")
            st.caption(f"Benefit: {s['benefit']}  ·  Documents needed: "
                       + ", ".join(DOCS[x]["label"] for x in s["docs"]))
            st.button("Apply now", key=f"apply_{sid}", type="primary", on_click=ui.go,
                      args=("apply",), kwargs={"scheme": sid})

view = st.session_state.view

if view == "domain":
    show_domain(st.session_state.domain)

elif view == "apply":
    show_apply(st.session_state.scheme)

elif view == "officer":
    show_officer_dashboard()

else:
    show_home()

ui.footer()