
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from backend.engine import evaluate
from backend.schemes import SCHEMES
def show_officer_dashboard():

    st.title("🏛️ Officer Dashboard")
    st.caption("Government Application Management Portal")

    # Demo records — replace with backend data later
    if "applications" not in st.session_state:
        st.session_state.applications = [
        {
            "Application ID": "GOV-001",
            "Applicant": "Arun Kumar",
            "Scheme": "Scholarship",
            "Date": "27 Nov 2026",
            "Status": "Pending",
            "Age": 19,
            "Marks": 78,
            "Income": "₹1,20,000",
            "Documents": ["Aadhaar Card", "Income Certificate", "Marksheet"],
            "Submitted Date": datetime.now() - timedelta(days=2)
        },
        {
            "Application ID": "GOV-002",
            "Applicant": "Priya Sharma",
            "Scheme": "Old Age Pension",
            "Date": "26 Nov 2026",
            "Status": "Approved",
            "Age": 67,
            "Income": "₹60,000",
            "Documents": ["Aadhaar Card", "Age Proof"],
            "Submitted Date": datetime.now() - timedelta(days=1)
        },
        {
            "Application ID": "GOV-003",
            "Applicant": "Rahul Kumar",
            "Scheme": "Medical Assistance",
            "Date": "25 Nov 2026",
            "Status": "Pending",
            "Age": 42,
            "Income": "₹1,80,000",
            "Documents": ["Aadhaar Card", "Medical Certificate"],
            "Submitted Date": datetime.now() - timedelta(days=9)
        },
        {
            "Application ID": "GOV-004",
            "Applicant": "Meena Devi",
            "Scheme": "Income Certificate",
            "Date": "24 Nov 2026",
            "Status": "Rejected",
            "Age": 35,
            "Income": "₹2,50,000",
            "Documents": ["Aadhaar Card"],
            "Submitted Date": datetime.now() - timedelta(days=5)
        }
    ]
    # Temporary decision history
    if "decision_history" not in st.session_state:
        st.session_state.decision_history = []
    applications = st.session_state.applications
    df = pd.DataFrame(applications)
    df["Days Pending"] = df.apply(
        lambda row: (
            (datetime.now() - row["Submitted Date"]).days
            if row["Status"] == "Pending"
            else 0
        ),
        axis=1
    )
    def get_ageing_status(row):
        if row["Status"] != "Pending":
            return "—"

        days = row["Days Pending"]

        if days <= 3:
            return "New"
        elif days <= 7:
            return "Waiting"
        else:
            return "Delayed"
    df["Ageing Status"] = df.apply(get_ageing_status, axis=1)

    df["Priority"] = df["Ageing Status"].map({
        "New": "Normal",
        "Waiting": "Medium",
        "Delayed": "High",
        "—": "Completed"
    })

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
    st.subheader("📊 Application Status Overview")

    chart_data = pd.DataFrame({
        "Status": ["Pending", "Approved", "Rejected"],
        "Applications": [pending, approved, rejected]
    })
    st.vega_lite_chart(
        chart_data,
        {
            "mark": {
                "type": "arc",
                "innerRadius": 50
            },
            "encoding": {
                "theta": {
                    "field": "Applications",
                    "type": "quantitative"
                },
                "color": {
                    "field": "Status",
                    "type": "nominal"
                },
                "tooltip": [
                    {"field": "Status", "type": "nominal"},
                    {"field": "Applications", "type": "quantitative"}
                ]
            }
        },
        use_container_width=True
    )
    st.subheader("⏳ Application Ageing Overview")

    new_count = len(df[df["Ageing Status"] == "New"])
    waiting_count = len(df[df["Ageing Status"] == "Waiting"])
    delayed_count = len(df[df["Ageing Status"] == "Delayed"])

    col1, col2, col3 = st.columns(3)

    col1.metric("🟢 New (0–3 days)", new_count)
    col2.metric("🟡 Waiting (4–7 days)", waiting_count)
    col3.metric("🔴 Delayed (8+ days)", delayed_count)
    st.divider()

    
    # Application filters and search
    st.subheader("📋 Application Management")

    search_query = st.text_input(
        "🔍 Search by Application ID or Applicant",
        placeholder="Example: GOV-001 or Arun Kumar"
    )

    status_filter = st.selectbox(
        "Filter by status",
        ["All", "Pending", "Approved", "Rejected"]
    )

    priority_filter = st.selectbox(
        "Filter by priority",
        ["All", "High", "Medium", "Normal", "Completed"]
    )

    filtered = df.copy()

    if status_filter != "All":
        filtered = filtered[
            filtered["Status"] == status_filter
        ]

    if priority_filter != "All":
        filtered = filtered[
            filtered["Priority"] == priority_filter
        ]

    
    if search_query.strip():
        filtered = filtered[
            filtered["Application ID"].str.contains(
                search_query, case=False, na=False
            )
            |
            filtered["Applicant"].str.contains(
                search_query, case=False, na=False
            )
        ]

    
    def highlight_priority(row):
        if row["Priority"] == "High":
            return ["background-color: #ffcccc; color: #990000"] * len(row)
        elif row["Priority"] == "Medium":
            return ["background-color: #fff0cc; color: #805500"] * len(row)
        elif row["Priority"] == "Normal":
            return ["background-color: #d9f2e6; color: #145c36"] * len(row)
        else:
            return [""] * len(row)

    styled_df = filtered.style.apply(highlight_priority, axis=1)

    st.dataframe(
        styled_df,
        use_container_width=True,
        hide_index=True
    )


    st.caption(f"Showing {len(filtered)} of {len(df)} applications.")


    st.subheader("📑 Export Summary")

    export_total = len(filtered)
    export_pending = len(filtered[filtered["Status"] == "Pending"])
    export_approved = len(filtered[filtered["Status"] == "Approved"])
    export_rejected = len(filtered[filtered["Status"] == "Rejected"])

    exp1, exp2, exp3, exp4 = st.columns(4)

    exp1.metric("Records", export_total)
    exp2.metric("Pending", export_pending)
    exp3.metric("Approved", export_approved)
    exp4.metric("Rejected", export_rejected)

    st.subheader("📑 Export Summary")

    export_total = len(filtered)
    export_pending = len(filtered[filtered["Status"] == "Pending"])
    export_approved = len(filtered[filtered["Status"] == "Approved"])
    export_rejected = len(filtered[filtered["Status"] == "Rejected"])

    exp1, exp2, exp3, exp4 = st.columns(4)

    exp1.metric("Records", export_total)
    exp2.metric("Pending", export_pending)
    exp3.metric("Approved", export_approved)
    exp4.metric("Rejected", export_rejected)

    csv_data = filtered.to_csv(index=False).encode("utf-8-sig")

    st.download_button(
        label="📥 Download Application Report",
        data=csv_data,
        file_name="government_application_report.csv",
        mime="text/csv"
    )


    # Application selection
    st.subheader("🔍 Review Application")

    selected_id = st.selectbox(
        "Select Application ID",
        df["Application ID"].tolist()
    )

    selected = df[df["Application ID"] == selected_id].iloc[0]

    st.markdown(
        f"### Application Status: `{selected['Status']}`"
    )

    st.subheader("📄 Applicant Details")

    col1, col2 = st.columns(2)

    with col1:
        st.write("**Age:**", selected["Age"])

    with col2:
        st.write("**Annual Income:**", selected["Income"])

    st.subheader("📁 Submitted Documents")

    for document in selected["Documents"]:
        st.write("✅", document)

    st.info("Demo document list only. Actual document previews will be connected later.")
    st.divider()
    st.subheader("🤖 Eligibility Evaluation")

    if selected["Scheme"] == "Scholarship":
        scholarship = SCHEMES["merit-scholarship"]

        # Demo inputs for testing the existing eligibility engine
        applicant_data = {
            "age": selected["Age"],
            "income": 120000,
            "marks": selected["Marks"]
        }

        uploaded_docs = [
            "aadhaar",
            "income_certificate",
            "marksheet"
        ]

        ai_decision = evaluate(
            scholarship,
            applicant_data,
            uploaded_docs
        )

        st.write("**Evaluation Result:**", ai_decision.status)

        if ai_decision.status == "APPROVED":
            st.success("All eligibility rules satisfied.")
        elif ai_decision.status == "REJECTED":
            st.error("Some eligibility rules were not satisfied.")
        else:
            st.warning("Additional information or documents are required.")

        st.write("**Eligibility Checks:**")

        for message, passed in ai_decision.checks:
            if passed:
                st.write("✅", message)
            else:
                st.write("❌", message)

        if ai_decision.reasons:
            st.write("**Reasons:**")
            for reason in ai_decision.reasons:
                st.write("•", reason)
    else:
        st.info(
            "Evaluation preview is currently configured "
            "for the Scholarship demo application only."
        )

    
    st.divider()
    
    st.subheader("⚖️ Officer Decision")

    if selected["Status"] == "Pending":

        decision = st.radio(
            "Choose your decision",
            ["Approve", "Reject"],
            horizontal=True
        )

        reason = ""

        if decision == "Reject":
            reason = st.text_area(
                "Reason for rejection (required)",
                placeholder="Explain why this application is being rejected..."
            )

        confirm = st.checkbox(
            "I have reviewed this application and confirm my decision."
        )

        if st.button("Confirm Decision", type="primary"):

            if not confirm:
                st.warning("Please confirm your decision.")

            elif decision == "Reject" and not reason.strip():
                st.warning("Please provide a reason for rejection.")

            else:
                for app in st.session_state.applications:
                    if app["Application ID"] == selected_id:
                        app["Status"] = (
                            "Approved" if decision == "Approve"
                            else "Rejected"
                        )

                st.session_state.decision_history.append({
                    "Application ID": selected_id,
                    "Applicant": selected["Applicant"],
                    "Scheme": selected["Scheme"],
                    "Decision": decision,
                    "Reason": reason.strip() if decision == "Reject" else "—",
                    "Date & Time": datetime.now().strftime(
                        "%d %b %Y, %I:%M %p"
                    )
                })

                st.success(
                    f"Application {decision.lower()}d successfully!"
                )
                st.rerun()

    else:
        st.info("This application already has a decision.")

    # Application Review History
    st.divider()
    st.subheader("📜 Application Review History")

    if st.session_state.decision_history:

        history_df = pd.DataFrame(
            st.session_state.decision_history
        )

        st.dataframe(
            history_df,
            use_container_width=True,
            hide_index=True
        )

    else:
        st.info("No officer decisions have been recorded yet.")


show_officer_dashboard()
