import os
from datetime import datetime

import streamlit as st
import plotly.express as px
from backend.rag import save_uploaded_scheme_md
from backend.store import (
    load_applications,
    record_officer_decision,
)

# ==============================================================================
# TAB 2: OFFICER DASHBOARD (Authenticated)
# ==============================================================================
def show_officer_dashboard(store_path):
    st.subheader("Step 5-6: Officer Dashboard & Scheme Admin")
    expected_passcode = os.getenv("OFFICER_PASSCODE", "govt2026")

    if not st.session_state.officer_authenticated:
        with st.container(border=True):
            st.warning("Officer authentication required to view citizen applications or manage schemes.")
            off_id_in = st.text_input("Officer ID", placeholder="e.g. officer", key="login_off_id")
            off_pass_in = st.text_input("Passcode", type="password", placeholder="Demo passcode: govt2026", key="login_off_pass")
            if st.button("Sign In as Officer", type="primary"):
                if off_id_in.strip() and off_pass_in == expected_passcode:
                    st.session_state.officer_authenticated = True
                    st.session_state.officer_id = off_id_in.strip()
                    st.rerun()
                else:
                    st.error("Invalid Officer ID or passcode.")
    else:
        col_hdr, col_out = st.columns([4, 1])
        col_hdr.success(f"Signed in as **{st.session_state.officer_id}**")
        if col_out.button("Logout"):
            st.session_state.officer_authenticated = False
            st.session_state.officer_id = ""
            st.rerun()

        with st.expander("Upload New Scheme Guidelines (.md) — Admin Only"):
            up_md = st.file_uploader("Upload a markdown (.md) scheme guideline file", type=["md"], key="scheme_md_up")
            if up_md is not None and st.button("Add Scheme to ChromaDB RAG"):
                content = up_md.getvalue().decode("utf-8", errors="ignore")
                meta = save_uploaded_scheme_md(up_md.name, content)
                st.success(f"Added scheme **{meta['name']}** (`{meta['id']}`) to `knowledge/` and ChromaDB!")
                st.rerun()

        apps = load_applications(store_path)
        if not apps:
            st.info("No applications submitted yet. Submit one in the Citizen Portal tab.")
        else:
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total", len(apps))
            c2.metric("Pending Review", sum(1 for a in apps if a.citizen_status == "PENDING_OFFICER_REVIEW"))
            c3.metric("Approved", sum(1 for a in apps if a.citizen_status == "APPROVED"))
            c4.metric("Rejected / Info", sum(1 for a in apps if a.citizen_status in ("REJECTED", "NEEDS_INFO")))
            
            # Application Status Distribution
            st.divider()
            st.subheader("📊 Application Status Distribution")

            status_counts = {
                "Pending Review": sum(
                    1 for a in apps
                    if a.citizen_status == "PENDING_OFFICER_REVIEW"
                ),
                "Approved": sum(
                    1 for a in apps
                    if a.citizen_status == "APPROVED"
                ),
                "Rejected": sum(
                    1 for a in apps
                    if a.citizen_status == "REJECTED"
                ),
                "Needs Info": sum(
                    1 for a in apps
                    if a.citizen_status == "NEEDS_INFO"
                ),
            }

            chart_data = {
                "Status": list(status_counts.keys()),
                "Applications": list(status_counts.values()),
            }

            fig = px.pie(
                chart_data,
                names="Status",
                values="Applications",
                hole=0.55,
                color="Status",
                color_discrete_map={
                    "Rejected": "#EF4444",
                    "Approved": "#22C55E",
                    "Pending Review": "#3B82F6",
                    "Needs Info": "#EAB308",
                },
            )

            fig.update_traces(
                textinfo="label+percent",
                hovertemplate="%{label}: %{value}<extra></extra>",
            )

            fig.update_layout(
                showlegend=True,
                margin=dict(t=20, b=20, l=20, r=20),
                legend_title_text="Application Status",
            )

            st.plotly_chart(fig, use_container_width=True)


                        
            # Application Ageing Overview
            st.subheader("Application Ageing Overview")
            today = datetime.now()

            new_count = 0
            waiting_count = 0
            delayed_count = 0
            completed_count = 0

            priority_map = {}

            for app in apps:
                if app.citizen_status != "PENDING_OFFICER_REVIEW":
                    completed_count += 1
                    priority_map[app.ref_no] = "Completed"
                    continue

                submitted_date = datetime.strptime(
                    app.submitted_at, "%d %b %Y, %I:%M %p"
                )

                days_pending = (today - submitted_date).days

                if days_pending <= 3:
                    new_count += 1
                    priority_map[app.ref_no] = "Normal"

                elif days_pending <= 7:
                    waiting_count += 1
                    priority_map[app.ref_no] = "Medium"

                else:
                    delayed_count += 1
                    priority_map[app.ref_no] = "High"

            age1, age2, age3, age4 = st.columns(4)

            age1.metric("New (0–3 days)", new_count)
            age2.metric("Waiting (4–7 days)", waiting_count)
            age3.metric("Delayed (>7 days)", delayed_count)
            age4.metric("Completed", completed_count)

            filter_col1, filter_col2 = st.columns(2)

            with filter_col1:
                status_filter = st.selectbox(
                    "Filter by status",
                    ["All", "PENDING_OFFICER_REVIEW", "APPROVED", "REJECTED", "NEEDS_INFO"],
                )

            with filter_col2:
                priority_filter = st.selectbox(
                    "Filter by priority",
                    ["All", "High", "Medium", "Normal", "Completed"],
                )

            filtered = [
                a for a in apps
                if (status_filter == "All" or a.citizen_status == status_filter)
                and (priority_filter == "All" or priority_map[a.ref_no] == priority_filter)
            ]
            # Export filtered applications
            import csv
            import io

            csv_buffer = io.StringIO()
            writer = csv.writer(csv_buffer)

            writer.writerow([
                "Reference Number",
                "Applicant Name",
                "Scheme",
                "Submitted At",
                "Status",
                "Priority",
                "Officer",
                "Decision Date",
                "Remarks",
            ])

            for rec in filtered:
                writer.writerow([
                    rec.ref_no,
                    rec.applicant_name,
                    rec.scheme_name,
                    rec.submitted_at,
                    rec.citizen_status,
                    priority_map[rec.ref_no],
                    rec.decided_by,
                    rec.decided_at,
                    rec.officer_remarks,
                ])

            st.download_button(
                label="Download Application Report (CSV)",
                data=csv_buffer.getvalue().encode("utf-8-sig"),
                file_name="government_application_report.csv",
                mime="text/csv",
            )
            for rec in filtered:
                with st.expander(
                    f"{rec.ref_no} — {rec.applicant_name} [{rec.citizen_status}] ({rec.source})",
                    expanded=(rec.citizen_status == "PENDING_OFFICER_REVIEW"),
                ):
                    st.caption(f"Submitted: {rec.submitted_at} | Scheme: {rec.scheme_name}")
                    col_left, col_right = st.columns(2)
                    with col_left:
                        st.markdown("**Applicant & Documents**")
                        st.json(rec.form_data)
                        if rec.document_refs:
                            st.markdown("**Uploaded original documents**")
                            for document in rec.document_refs:
                                st.caption(
                                    f"{document.get('document_key', 'document')} — "
                                    f"{document.get('original_filename', 'unknown')} "
                                    f"({document.get('size_bytes', 0)} bytes)"
                                )
                        if rec.timeline:
                            st.markdown("**Workflow timeline**")
                            for event in rec.timeline:
                                st.caption(
                                    f"{event.get('timestamp', '')} — "
                                    f"{event.get('event', '')}: {event.get('details', '')}"
                                )
                        if rec.digilocker_docs_summary:
                            st.markdown("**DigiLocker Verified Docs**")
                            for d in rec.digilocker_docs_summary:
                                st.write(f"• `{d['doc_type']}` ({d['issuer']} — `{d['doc_number']}`)")
                    with col_right:
                        ai = rec.ai_findings
                        st.markdown("**AI + ChromaDB RAG Findings**")
                        st.write(
                            f"Verdict: **{ai.get('recommendation')}** "
                            f"({int(ai.get('confidence', 0) * 100)}% confidence)"
                        )
                        st.write(ai.get("summary", ""))
                        for chk in ai.get("checks", []):
                            badge = "[PASS]" if chk.get("passed") else "[FAIL]"
                            st.write(f"{badge} {chk.get('name')}: {chk.get('detail')}")

                    if rec.ai_findings.get("cited_guidelines"):
                        st.markdown("**Cited Official Guidelines (ChromaDB RAG):**")
                        for cite in rec.ai_findings["cited_guidelines"]:
                            st.caption(f"• **{cite['section_id']} ({cite['title']}):** {cite['text']}")

                    st.divider()
                    st.markdown("**Officer Final Decision**")
                    officer_name = st.text_input(
                        "Officer Name",
                        value=rec.decided_by or "District Nodal Officer",
                        key=f"off_name_{rec.ref_no}",
                    )
                    remarks = st.text_area(
                        "Decision Remarks / Instructions for Citizen",
                        value=rec.officer_remarks or rec.ai_findings.get("citizen_instructions", ""),
                        key=f"off_rem_{rec.ref_no}",
                    )
                    confirm_decision = st.checkbox(
                        "I have reviewed this application and confirm my decision.",
                        key=f"confirm_{rec.ref_no}",
                    )

                    b1, b2, b3 = st.columns(3)

                    if b1.button("Approve", key=f"app_{rec.ref_no}"):
                        if confirm_decision:
                            record_officer_decision(
                                rec.ref_no, "APPROVED", remarks, officer_name, store_path
                            )
                            st.success("Application approved successfully!")
                            st.rerun()
                        else:
                            st.warning("Please confirm your decision first.")

                    if b2.button("Reject", key=f"rej_{rec.ref_no}"):
                        if confirm_decision:
                            if remarks.strip():
                                record_officer_decision(
                                    rec.ref_no, "REJECTED", remarks, officer_name, store_path
                                )
                                st.success("Application rejected.")
                                st.rerun()
                            else:
                                st.warning("Please provide remarks before rejecting.")
                        else:
                            st.warning("Please confirm your decision first.")

                    if b3.button("Request Info", key=f"inf_{rec.ref_no}"):
                        if confirm_decision:
                            if remarks.strip():
                                record_officer_decision(
                                    rec.ref_no, "NEEDS_INFO", remarks, officer_name, store_path
                                )
                                st.success("Additional information requested.")
                                st.rerun()
                            else:
                                st.warning("Please explain what information is required.")
                        else:
                            st.warning("Please confirm your decision first.")
        # Application Review History
        st.divider()
        st.subheader("📜 Application Review History")

        reviewed_apps = [
            app for app in apps
            if app.citizen_status in ("APPROVED", "REJECTED", "NEEDS_INFO")
        ]

        if reviewed_apps:
            history_data = []

            for app in reviewed_apps:
                history_data.append({
                    "Reference Number": app.ref_no,
                    "Applicant": app.applicant_name,
                    "Scheme": app.scheme_name,
                    "Decision": app.citizen_status,
                    "Officer": app.decided_by,
                    "Decision Date": app.decided_at,
                    "Remarks": app.officer_remarks,
                })

            st.dataframe(
                history_data,
                use_container_width=True,
                hide_index=True,
            )
        else:
            st.info("No officer decisions have been recorded yet.")                       
