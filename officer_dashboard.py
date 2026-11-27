
import streamlit as st
import pandas as pd

def show_officer_dashboard():

    st.title("🏛️ Officer Dashboard")
    st.caption("Government Application Management Portal")

    # Demo records — replace with backend data later
    applications = [
        {
            "Application ID": "GOV-001",
            "Applicant": "Arun Kumar",
            "Scheme": "Scholarship",
            "Date": "27 Nov 2026",
            "Status": "Pending"
        },
        {
            "Application ID": "GOV-002",
            "Applicant": "Priya Sharma",
            "Scheme": "Old Age Pension",
            "Date": "26 Nov 2026",
            "Status": "Approved"
        },
        {
            "Application ID": "GOV-003",
            "Applicant": "Rahul Kumar",
            "Scheme": "Medical Assistance",
            "Date": "25 Nov 2026",
            "Status": "Pending"
        },
        {
            "Application ID": "GOV-004",
            "Applicant": "Meena Devi",
            "Scheme": "Income Certificate",
            "Date": "24 Nov 2026",
            "Status": "Rejected"
        }
    ]

    df = pd.DataFrame(applications)

    st.info("Demo data only — not connected to live applications.")

    # Dashboard statistics
    total = len(df)
    pending = len(df[df["Status"] == "Pending"])
    approved = len(df[df["Status"] == "Approved"])
    rejected = len(df[df["Status"] == "Rejected"])

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Applications", total)
    c2.metric("Pending", pending)
    c3.metric("Approved", approved)
    c4.metric("Rejected", rejected)

    st.divider()

    # Application filters
    st.subheader("📋 Application Management")

    status_filter = st.selectbox(
        "Filter by status",
        ["All", "Pending", "Approved", "Rejected"]
    )

    if status_filter != "All":
        filtered = df[df["Status"] == status_filter]
    else:
        filtered = df

    st.dataframe(
        filtered,
        use_container_width=True,
        hide_index=True
    )

    # Application selection
    st.subheader("🔍 Review Application")

    selected_id = st.selectbox(
        "Select Application ID",
        df["Application ID"].tolist()
    )

    selected = df[df["Application ID"] == selected_id].iloc[0]

    st.write("**Applicant:**", selected["Applicant"])
    st.write("**Scheme:**", selected["Scheme"])
    st.write("**Current Status:**", selected["Status"])

    st.caption(
        "Document preview and officer decision controls "
        "will be added in the next development phase."
    )
show_officer_dashboard()