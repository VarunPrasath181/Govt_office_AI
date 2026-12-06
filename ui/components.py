"""Reusable components for Govt Office AI.

Two layers:
  * ``*_html`` functions are pure: they take plain Python data and return an HTML
    string. They never touch Streamlit, so they are easy to unit test.
  * ``render_*`` functions call Streamlit and return what the user did
    (a search text, a clicked button, ...). Your own backend code stays in charge.

Every piece of text that comes from data is passed through ``html.escape``.
"""
from __future__ import annotations

import html
import re
from datetime import datetime
from turtle import st
from typing import Any, Callable, Iterable, Optional, Sequence

from ui.theme import TEXT_SCALES

esc = html.escape


def _clean(markup: str) -> str:
    """Remove blank lines/indentation so Streamlit's Markdown keeps this as one HTML block."""
    return "\n".join(line.strip() for line in markup.splitlines() if line.strip())


def _md(markup: str) -> None:
    import streamlit as st

    st.markdown(_clean(markup), unsafe_allow_html=True)


# ==========================================================================
# Icons (24x24 stroke icons, original paths)
# ==========================================================================
_ICONS = {
    "education": '<path d="M2 9l10-5 10 5-10 5z"/><path d="M6 11.5V16c0 1.5 3 3 6 3s6-1.5 6-3v-4.5"/>',
    "health": '<path d="M12 21s-7-4.6-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 11c0 5.4-7 10-7 10z"/><path d="M12 9v5M9.5 11.5h5"/>',
    "welfare": '<circle cx="9" cy="8" r="3"/><circle cx="17" cy="9" r="2.4"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/><path d="M15.5 14.2c3 0 5.5 2 5.5 5.3"/>',
    "agriculture": '<path d="M12 21V9"/><path d="M12 9C12 5 9 3 5 3c0 4 2 6 7 6z"/><path d="M12 13c0-3.5 2.5-5.5 7-5.5 0 3.5-2.5 5.5-7 5.5z"/>',
    "employment": '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/><path d="M3 13h18"/>',
    "women": '<circle cx="12" cy="8" r="4"/><path d="M12 12v8M9 17h6"/>',
    "housing": '<path d="M3 11l9-7 9 7"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
    "revenue": '<path d="M7 3h7l5 5v13H7z"/><path d="M14 3v5h5"/><path d="M10 13h6M10 17h6"/>',
    "business": '<path d="M4 21V8l8-4 8 4v13"/><path d="M9 21v-5h6v5"/><path d="M8 11h2M14 11h2"/>',
    "identity": '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="11" r="2"/><path d="M6 16c.5-1.6 1.7-2.2 3-2.2s2.5.6 3 2.2M14 10h4M14 14h3"/>',
    "finance": '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
    "other": '<rect x="4" y="4" width="7" height="7" rx="1"/><rect x="13" y="4" width="7" height="7" rx="1"/><rect x="4" y="13" width="7" height="7" rx="1"/><rect x="13" y="13" width="7" height="7" rx="1"/>',
    "total": '<path d="M5 4h14v16H5z"/><path d="M9 9h6M9 13h6M9 17h3"/>',
    "pending": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "approved": '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l2.7 2.7L16 9.5"/>',
    "rejected": '<circle cx="12" cy="12" r="9"/><path d="M9 9l6 6M15 9l-6 6"/>',
}
_CATEGORY_KEYWORDS = (
    ("educat", "education"), ("scholar", "education"), ("health", "health"), ("medic", "health"),
    ("pension", "welfare"), ("welfare", "welfare"), ("farm", "agriculture"), ("agri", "agriculture"),
    ("employ", "employment"), ("skill", "employment"), ("women", "women"), ("child", "women"),
    ("hous", "housing"), ("revenue", "revenue"), ("certificate", "revenue"), ("g2c", "revenue"),
    ("business", "business"), ("licen", "business"), ("regulat", "business"),
    ("identity", "identity"), ("financ", "finance"),
)


def icon_svg(name: str) -> str:
    body = _ICONS.get(name, _ICONS["other"])
    return (f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">{body}</svg>')


def category_icon(category: str) -> str:
    low = (category or "").lower()
    for needle, icon in _CATEGORY_KEYWORDS:
        if needle in low:
            return icon_svg(icon)
    return icon_svg("other")


EMBLEM_SVG = (
    '<svg width="44" height="44" viewBox="0 0 44 44" role="img" aria-label="Govt Office AI emblem">'
    '<rect x="1" y="1" width="42" height="42" rx="10" fill="#C9972B"/>'
    '<path d="M22 8l12 6v2H10v-2z" fill="#071A33"/>'
    '<rect x="12" y="18" width="3" height="12" fill="#071A33"/><rect x="20.5" y="18" width="3" height="12" fill="#071A33"/>'
    '<rect x="29" y="18" width="3" height="12" fill="#071A33"/><rect x="9" y="31" width="26" height="3" fill="#071A33"/></svg>'
)


# ==========================================================================
# Status + priority
# ==========================================================================
STATUS_STYLES = {
    "DRAFT": ("Draft", "○", "neutral"),
    "SUBMITTED": ("Submitted", "●", "info"),
    "PROCESSING": ("Processing", "◐", "info"),
    "UNDER_OFFICER_REVIEW": ("Under officer review", "◐", "warn"),
    "PENDING": ("Pending review", "◐", "warn"),
    "NEEDS_INFORMATION": ("Needs information", "!", "warn"),
    "RESUBMITTED": ("Resubmitted", "↻", "info"),
    "APPROVED": ("Approved", "✓", "success"),
    "REJECTED": ("Rejected", "✕", "danger"),
    "CLOSED": ("Closed", "■", "neutral"),
}
PRIORITY_STYLES = {"HIGH": ("High priority", "▲", "danger"), "MEDIUM": ("Medium priority", "■", "warn"),
                   "NORMAL": ("Normal priority", "●", "neutral"), "LOW": ("Low priority", "▼", "neutral")}


def _key(value: Any) -> str:
    return re.sub(r"[\s\-]+", "_", str(value or "").strip()).upper()


def status_badge_html(status: Any) -> str:
    """A badge that always carries a text label and a symbol (never colour alone)."""
    label, glyph, tone = STATUS_STYLES.get(_key(status), (str(status or "Unknown").replace("_", " ").capitalize(), "•", "neutral"))
    return f'<span class="go-badge go-tone-{tone}"><i aria-hidden="true">{glyph}</i>{esc(label)}</span>'


def priority_badge_html(priority: Any) -> str:
    label, glyph, tone = PRIORITY_STYLES.get(_key(priority), (str(priority or "Normal").capitalize(), "●", "neutral"))
    return f'<span class="go-badge go-tone-{tone}"><i aria-hidden="true">{glyph}</i>{esc(label)}</span>'


# ==========================================================================
# Small helpers
# ==========================================================================
def section_heading_html(title: str, subtitle: str = "", anchor: str = "") -> str:
    ident = f' id="{esc(anchor)}"' if anchor else ""
    sub = f"<p>{esc(subtitle)}</p>" if subtitle else ""
    return f'<div class="go-section"{ident}><h2>{esc(title)}</h2>{sub}</div>'


def sub_heading_html(title: str) -> str:
    return f'<div class="go-sub">{esc(title)}</div>'


def notice_html(text: str, kind: str = "info") -> str:
    return f'<div class="go-notice {esc(kind)}" role="note">{esc(text)}</div>'


def empty_state_html(title: str, hint: str = "") -> str:
    return f'<div class="go-empty"><b>{esc(title)}</b>{esc(hint)}</div>'


def format_date(value: Any, with_time: bool = False) -> str:
    """Accepts datetime, ISO string or anything else; returns a friendly string."""
    if value in (None, ""):
        return "Not available"
    dt = value if isinstance(value, datetime) else None
    if dt is None:
        try:
            dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return str(value)
    return dt.strftime("%d %b %Y, %I:%M %p" if with_time else "%d %b %Y")


def _as_list(value: Any) -> list[str]:
    if value in (None, "", [], {}):
        return []
    if isinstance(value, dict):
        return [f"{k}: {v}" for k, v in value.items()]
    if isinstance(value, (list, tuple, set)):
        return [str(v) for v in value if str(v).strip()]
    return [line.strip(" -•\t") for line in str(value).splitlines() if line.strip()]


# ==========================================================================
# Scheme data normalisation (cards are generated from YOUR scheme data)
# ==========================================================================
_ALIASES = {
    "id": ("id", "scheme_id", "code", "slug"),
    "name": ("name", "title", "scheme_name"),
    "category": ("category", "domain", "type"),
    "description": ("description", "summary", "objective", "about"),
    "department": ("department", "dept", "ministry"),
    "jurisdiction": ("jurisdiction", "level", "government"),
    "eligibility": ("eligibility", "eligibility_criteria", "criteria"),
    "eligibility_summary": ("eligibility_summary", "eligibility_short"),
    "benefits": ("benefits", "benefit"),
    "documents": ("documents", "required_documents", "docs"),
    "procedure": ("procedure", "application_procedure", "steps", "how_to_apply"),
    "faqs": ("faqs", "faq"),
    "guideline": ("guideline", "guideline_reference", "sources", "source", "source_url"),
    "last_verified": ("last_verified", "last_verified_date", "verified_on"),
    "status": ("status", "active"),
    "source_type": ("source_type", "content_type"),
    "popular": ("popular", "featured"),
    "added": ("added", "added_on", "created_at"),
    "authority": ("approval_authority", "authority"),
}


def normalize_scheme(raw: Any) -> dict[str, Any]:
    """Map whatever field names your scheme data uses onto one predictable shape.

    ``raw`` may be a dict or any object with attributes (dataclass, pydantic model, ...).
    Missing information stays empty - it is never invented.
    """
    get = (lambda k: raw.get(k)) if isinstance(raw, dict) else (lambda k: getattr(raw, k, None))
    out: dict[str, Any] = {}
    for field, names in _ALIASES.items():
        out[field] = next((get(n) for n in names if get(n) not in (None, "")), None)
    name = str(out["name"] or "Untitled scheme")
    out["name"] = name
    out["id"] = str(out["id"] or re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_"))
    out["category"] = str(out["category"] or "Other public services")
    out["description"] = str(out["description"] or "")
    elig = _as_list(out["eligibility"])
    out["eligibility"] = elig
    out["eligibility_summary"] = str(out["eligibility_summary"] or (elig[0] if elig else ""))
    for k in ("benefits", "documents", "procedure"):
        out[k] = _as_list(out[k])
    faqs = out["faqs"] or []
    out["faqs"] = [f for f in faqs if isinstance(f, dict)] if isinstance(faqs, (list, tuple)) else []
    active = out["status"]
    out["active"] = (str(active).strip().lower() not in {"inactive", "closed", "false", "0", "retired"}) if active is not None else True
    out["is_demo"] = str(out["source_type"] or "").lower() in {"demo", "demonstration", "demo-only"}
    out["popular"] = bool(out["popular"])
    return out


# ==========================================================================
# Pure HTML builders
# ==========================================================================
def scheme_card_html(s: dict[str, Any]) -> str:
    elig = (f'<div class="go-card-elig"><b>Who can apply:</b> {esc(s["eligibility_summary"])}</div>'
            if s.get("eligibility_summary") else "")
    status = ('<span class="go-badge go-tone-success"><i aria-hidden="true">✓</i>Open for applications</span>' if s.get("active", True)
              else '<span class="go-badge go-tone-neutral"><i aria-hidden="true">■</i>Not accepting applications</span>')
    demo = '<span class="go-badge go-tone-warn"><i aria-hidden="true">!</i>Demonstration</span>' if s.get("is_demo") else ""
    return _clean(f"""
    <div class="go-card-top"><span class="go-ico">{category_icon(s["category"])}</span><span class="go-chip">{esc(s["category"])}</span></div>
    <div class="go-card-title">{esc(s["name"])}</div>
    <p class="go-card-desc">{esc(s["description"][:190] + ("…" if len(s["description"]) > 190 else ""))}</p>
    {elig}
    <div style="display:flex;gap:.4rem;flex-wrap:wrap;margin-bottom:.5rem">{status}{demo}</div>
    """)


def kpi_cards_html(items: Sequence[dict[str, Any]]) -> str:
    """items: [{label, value, tone, icon, sub?}]"""
    cells = []
    for it in items:
        tone = it.get("tone", "info")
        sub = f'<div class="sub">{esc(str(it["sub"]))}</div>' if it.get("sub") else ""
        cells.append(
            f'<div class="go-kpi go-tone-{esc(tone)}" style="background:var(--go-paper)">'
            f'<div class="lbl">{icon_svg(it.get("icon", "total"))}<span>{esc(str(it["label"]))}</span></div>'
            f'<div class="val">{esc(str(it["value"]))}</div>{sub}</div>')
    return f'<div class="go-kpis" role="list">{"".join(cells)}</div>'


_DONUT_COLORS = {"success": "#1E7B4F", "warn": "#D98A1F", "danger": "#B3261E", "info": "#1D5FA8", "neutral": "#7A8699"}


def donut_chart_html(counts: dict[str, int], title: str = "Applications by status") -> str:
    """Accessible SVG donut + text legend. ``counts`` maps a status to a number."""
    data = [(k, int(v)) for k, v in counts.items() if int(v) > 0]
    total = sum(v for _, v in data)
    if not total:
        return empty_state_html("No applications yet", "The chart appears when applications are submitted.")
    r, c = 70, 2 * 3.14159265 * 70
    offset, arcs, legend = 0.0, [], []
    for key, val in data:
        label, _glyph, tone = STATUS_STYLES.get(_key(key), (str(key).replace("_", " ").capitalize(), "•", "neutral"))
        color = _DONUT_COLORS[tone]
        length = c * val / total
        arcs.append(f'<circle cx="90" cy="90" r="{r}" fill="none" stroke="{color}" stroke-width="26" '
                    f'stroke-dasharray="{length:.2f} {c - length:.2f}" stroke-dashoffset="{-offset:.2f}" transform="rotate(-90 90 90)"/>')
        offset += length
        legend.append(f'<li><span class="sw" style="background:{color}"></span>{esc(label)}'
                      f'<span class="n">{val} ({val * 100 / total:.0f}%)</span></li>')
    summary = ", ".join(f"{STATUS_STYLES.get(_key(k), (str(k), '', ''))[0]} {v}" for k, v in data)
    return _clean(f"""
    <div class="go-panel"><h3>{esc(title)}</h3>
    <div class="go-donut">
      <svg viewBox="0 0 180 180" role="img" aria-label="{esc(title)}: {esc(summary)}">
        {''.join(arcs)}
        <text x="90" y="88" text-anchor="middle" font-size="26" font-weight="700" fill="#0B2545" font-family="serif">{total}</text>
        <text x="90" y="108" text-anchor="middle" font-size="11" fill="#5B6B7F">total</text>
      </svg>
      <ul class="go-legend">{''.join(legend)}</ul>
    </div></div>""")


def ageing_cards_html(ageing: dict[str, int]) -> str:
    """ageing: your existing ageing numbers keyed New / Waiting / Delayed / Completed (case-insensitive)."""
    low = {str(k).lower(): v for k, v in ageing.items()}
    spec = (("new", "New applications", "Recently submitted"), ("waiting", "Waiting applications", "Awaiting action"),
            ("delayed", "Delayed applications", "Past the expected review time"), ("completed", "Completed applications", "Decision recorded"))
    cells = "".join(f'<div class="go-age"><div class="lbl">{lbl}</div><div class="val">{esc(str(low.get(k, 0)))}</div><div class="sub">{sub}</div></div>'
                    for k, lbl, sub in spec)
    return f'<div class="go-panel"><h3>Application ageing</h3><div class="go-ageing">{cells}</div></div>'


def data_table_html(columns: Sequence[str], rows: Iterable[dict[str, Any]], caption: str = "Table") -> str:
    """Responsive, scrollable table. Columns named like 'status' / 'priority' get badges."""
    rows = list(rows)
    if not rows:
        return empty_state_html("Nothing to show", "There are no records that match these filters.")
    head = "".join(f'<th scope="col">{esc(c)}</th>' for c in columns)
    body = []
    for row in rows:
        cells = []
        for c in columns:
            v = row.get(c, "")
            kind = c.strip().lower()
            if kind in {"status", "decision", "new status"} and v not in ("", None):
                cells.append(f"<td>{status_badge_html(v)}</td>")
            elif kind == "priority" and v not in ("", None):
                cells.append(f"<td>{priority_badge_html(v)}</td>")
            else:
                cells.append(f"<td>{esc(str(v))}</td>")
        body.append(f'<tr>{"".join(cells)}</tr>')
    return (f'<div class="go-table-wrap" tabindex="0" role="region" aria-label="{esc(caption)}">'
            f'<table class="go-table"><caption class="sr-only">{esc(caption)}</caption>'
            f'<thead><tr>{head}</tr></thead><tbody>{"".join(body)}</tbody></table></div>')


def application_summary_html(app: dict[str, Any]) -> str:
    """Key facts grid used in the officer expander and on the tracking page."""
    fields = (("Reference number", app.get("reference")), ("Applicant", app.get("applicant")), ("Scheme", app.get("scheme")),
              ("Submitted", format_date(app.get("submitted_at"), True)), ("Last updated", format_date(app.get("updated_at"), True)))
    items = "".join(f"<div><dt>{esc(k)}</dt><dd>{esc(str(v if v not in (None, '') else 'Not available'))}</dd></div>" for k, v in fields)
    badges = status_badge_html(app.get("status")) + (" " + priority_badge_html(app["priority"]) if app.get("priority") else "")
    return f'<dl class="go-appgrid">{items}<div><dt>Status</dt><dd>{badges}</dd></div></dl>'


def build_timeline(history: Sequence[dict[str, Any]], status: Any) -> list[dict[str, Any]]:
    """Turn REAL history rows into timeline steps. Nothing is invented.

    history rows: {"status" or "event": ..., "timestamp": ..., "note": ...}
    The last step is 'current' unless the application reached a final status.
    """
    steps = []
    for row in history:
        raw = row.get("status") or row.get("event") or row.get("new_status") or ""
        label = STATUS_STYLES.get(_key(raw), (str(raw).replace("_", " ").capitalize(), "", ""))[0]
        steps.append({"label": label, "timestamp": row.get("timestamp") or row.get("at"), "note": row.get("note") or row.get("remarks") or "",
                      "state": "done"})
    final = _key(status) in {"APPROVED", "REJECTED", "CLOSED"}
    if steps and not final:
        steps[-1]["state"] = "current"
    return steps


def timeline_html(steps: Sequence[dict[str, Any]]) -> str:
    if not steps:
        return empty_state_html("No history yet", "Events appear here as your application moves forward.")
    items = []
    for i, s in enumerate(steps, 1):
        state = s.get("state", "done")
        mark = "✓" if state == "done" else str(i)
        cur = ' aria-current="step"' if state == "current" else ""
        words = {"done": "Completed", "current": "Current stage"}.get(state, "")
        when = f'<time>{esc(format_date(s.get("timestamp"), True))}</time>' if s.get("timestamp") else ""
        note = f'<div class="note">{esc(str(s["note"]))}</div>' if s.get("note") else ""
        items.append(f'<li class="{esc(state)}"{cur}><span class="go-dot" aria-hidden="true">{mark}</span>'
                     f'<b>{esc(str(s["label"]))}</b><span class="sr-only">{words}</span>{when}{note}</li>')
    return f'<ol class="go-tl" aria-label="Application progress">{"".join(items)}</ol>'


def receipt_html(app: dict[str, Any], issuer: str = "Govt Office AI") -> str:
    """A complete, print-friendly HTML acknowledgement receipt (standalone document)."""
    docs = _as_list(app.get("documents"))
    doc_rows = "".join(f"<li>{esc(d)}</li>" for d in docs) or "<li>No documents recorded</li>"
    rows = (("Application reference", app.get("reference")), ("Scheme", app.get("scheme")), ("Applicant", app.get("applicant")),
            ("Submitted on", format_date(app.get("submitted_at"), True)), ("Current status", STATUS_STYLES.get(_key(app.get("status")), (app.get("status"), "", ""))[0]),
            ("Verification", app.get("verification") or "Documents are reviewed by an authorised officer."))
    table = "".join(f"<tr><th scope='row'>{esc(k)}</th><td>{esc(str(v if v not in (None, '') else 'Not available'))}</td></tr>" for k, v in rows)
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Acknowledgement receipt {esc(str(app.get('reference', '')))}</title>
<style>
body{{font-family:'Noto Sans',Segoe UI,Arial,sans-serif;color:#14213D;margin:0;background:#FAF7F0}}
.sheet{{max-width:760px;margin:24px auto;background:#fff;border:1px solid #E3DED2;border-top:8px solid #0B2545;padding:32px}}
h1{{font-family:'Noto Serif',Georgia,serif;color:#0B2545;margin:0 0 4px;font-size:1.6rem}}
.sub{{color:#5B6B7F;margin:0 0 20px}} table{{width:100%;border-collapse:collapse}}
th{{text-align:left;width:38%;color:#5B6B7F;font-weight:600;padding:9px 8px;border-bottom:1px solid #E3DED2}}
td{{padding:9px 8px;border-bottom:1px solid #E3DED2;font-weight:600}}
.note{{margin-top:20px;padding:12px 14px;background:#E3EEFA;border-left:4px solid #1D5FA8;font-size:.92rem}}
h2{{font-size:1.05rem;color:#0B2545;margin:22px 0 6px}} footer{{margin-top:24px;font-size:.8rem;color:#5B6B7F}}
@media print{{body{{background:#fff}}.sheet{{border:0;margin:0;max-width:none}}}}
</style></head><body><main class="sheet">
<h1>{esc(issuer)}</h1><p class="sub">Application acknowledgement receipt</p>
<table>{table}</table>
<h2>Submitted documents</h2><ul>{doc_rows}</ul>
<div class="note"><b>Please note:</b> this receipt confirms that your application was received. It is not a decision. You will be told here and in the portal when an officer approves, rejects or asks for more information.</div>
<footer>Keep this reference number to track your application. Generated on {esc(format_date(datetime.now(), True))}.</footer>
</main></body></html>"""


# ==========================================================================
# Streamlit renderers
# ==========================================================================
def _container(key: str, **kwargs):
    import streamlit as st

    try:
        return st.container(key=key, **kwargs)
    except TypeError:  # very old Streamlit: styling by key is unavailable but the app still works
        return st.container(**kwargs)


def navigate(page: str) -> None:
    """Use as an on_click callback to change page: st.button("Back", on_click=navigate, args=("Citizen Portal",))"""
    import streamlit as st

    st.session_state["nav_page"] = page
    st.session_state["nav_desktop"] = page
    st.session_state["nav_mobile"] = page


def _sync_nav(source_key: str) -> None:
    import streamlit as st

    navigate(st.session_state[source_key])


LANGUAGES = ["English", "தமிழ் (Tamil)", "हिन्दी (Hindi)", "తెలుగు (Telugu)", "മലയാളം (Malayalam)", "ಕನ್ನಡ (Kannada)", "বাংলা (Bengali)", "मराठी (Marathi)"]


def render_header(pages: Sequence[str], default: Optional[str] = None) -> str:
    """Top bar: brand, navigation, language selector, accessibility settings. Returns the selected page.

    The selected language is stored in ``st.session_state["ui_language"]`` for your translation code to read.
    Text size and contrast are applied by ``inject_theme`` on the next run.
    """
    import streamlit as st

    st.session_state.setdefault("nav_page", default or pages[0])
    current = st.session_state["nav_page"] if st.session_state["nav_page"] in pages else pages[0]
    st.session_state["nav_page"] = current
    st.session_state.setdefault("nav_desktop", current)
    st.session_state.setdefault("nav_mobile", current)

    with _container("topbar"):
        c_brand, c_nav, c_lang, c_acc = st.columns([2.6, 4.6, 1.5, 1.3], vertical_alignment="center")
        with c_brand:
            _md(f'<div class="go-brand">{EMBLEM_SVG}<div><b>Govt Office AI</b><small>Unified Digital Government Services</small></div></div>')
        with c_nav:
            st.radio("Main navigation", list(pages), horizontal=True, key="nav_desktop", label_visibility="collapsed",
                     on_change=_sync_nav, args=("nav_desktop",))
            with _container("menu_mobile"):
                with st.popover("Menu", use_container_width=True):
                    st.radio("Go to", list(pages), key="nav_mobile", on_change=_sync_nav, args=("nav_mobile",))
        with c_lang:
            st.selectbox("Language", LANGUAGES, key="ui_language", label_visibility="collapsed")
        with c_acc:
            with st.popover("Accessibility", use_container_width=True):
                st.radio("Text size", list(TEXT_SCALES), key="ui_text_scale_label", horizontal=True)
                st.toggle("High contrast", key="ui_high_contrast")
                st.caption("Changes apply immediately to every page.")
    return st.session_state["nav_page"]


def render_hero(title: str = "Government Services, Made Simpler.",
                subtitle: str = "Find the scheme that fits you, check what you need, apply online and follow your application, all in one place.",
                trust_points: Sequence[str] = ("Clear eligibility checks", "Officer-reviewed decisions", "Track every step"),
                search_key: str = "scheme_search") -> str:
    """Photographic hero with the main scheme search. Returns the text typed in the search box."""
    import streamlit as st

    with _container("hero"):
        _md(f'<h1>{esc(title)}</h1><div class="go-hero-rule"></div><p class="go-hero-lead">{esc(subtitle)}</p>')
        query = st.text_input("Search schemes and services", key=search_key, placeholder="Try: scholarship, income certificate, farmer support")
        trust = "".join(f"<span>{esc(t)}</span>" for t in trust_points)
        _md(f'<div class="go-hero-trust">{trust}</div>'
            '<a class="go-hero-cta" href="#explore-services">Browse all services</a>'
            '<p style="margin-top:.9rem;font-size:.92rem">Not sure which scheme fits? Ask the assistant (bottom right of the screen).</p>')
    return query or ""


def render_scheme_catalogue(schemes: Sequence[Any], query: str = "", key: str = "catalogue", columns: int = 3) -> tuple[Optional[str], Optional[str]]:
    """Filters + responsive card grid built from your scheme data.

    Returns (action, scheme_id) where action is "details", "apply" or None.
    """
    import streamlit as st

    items = [normalize_scheme(s) for s in schemes]
    _md(section_heading_html("Explore Government Services", "Search or choose a category to see schemes you may be able to apply for.", "explore-services"))

    popular = [s for s in items if s["popular"]][:4]
    if popular:
        st.markdown("**Popular services**")
        for col, s in zip(st.columns(len(popular)), popular):
            if col.button(s["name"], key=f"{key}_pop_{s['id']}", use_container_width=True):
                return "details", s["id"]

    cats = ["All categories"] + sorted({s["category"] for s in items})
    with _container("cat_filter"):
        chosen = st.selectbox(
        "Choose Department",
        cats,
        key=f"{key}_category",
    )

    q = query.strip().lower()
    shown = [s for s in items
             if (chosen == "All categories" or s["category"] == chosen)
             and (not q or q in " ".join([s["name"], s["category"], s["description"], s["eligibility_summary"]]).lower())]

    st.caption(f"Showing {len(shown)} of {len(items)} services")
    if not shown:
        _md(empty_state_html("No services match your search", "Try a shorter word or choose All categories."))
        return None, None

    action: tuple[Optional[str], Optional[str]] = (None, None)
    for start in range(0, len(shown), columns):
        row = shown[start:start + columns]
        for col, s in zip(st.columns(columns), row):
            with col:
                with _container(f"scheme_card_{s['id']}"):
                    _md(scheme_card_html(s))
                    b1, b2 = st.columns(2)
                    if b1.button("View details", key=f"{key}_view_{s['id']}", use_container_width=True):
                        action = ("details", s["id"])
                    if b2.button("Apply now", key=f"{key}_apply_{s['id']}", type="primary", use_container_width=True, disabled=not s["active"]):
                        action = ("apply", s["id"])
    return action


def _list_html(items: list[str], ordered: bool = False) -> str:
    if not items:
        return '<p style="color:#5B6B7F">Official information for this section has not been added yet.</p>'
    tag, cls = ("ol", "go-steps") if ordered else ("ul", "go-list")
    return f'<{tag} class="{cls}">' + "".join(f"<li>{esc(i)}</li>" for i in items) + f"</{tag}>"


def render_scheme_detail(raw_scheme: Any, key: str = "detail") -> Optional[str]:
    """Structured detail page. Returns "apply", "back" or None."""
    import streamlit as st

    s = normalize_scheme(raw_scheme)
    demo = notice_html("Demonstration content. This is not an official government record.", "demo") if s["is_demo"] else ""
    meta = "".join(f"<span><b>{esc(k)}:</b> {esc(str(v))}</span>" for k, v in (
        ("Department", s["department"]), ("Jurisdiction", s["jurisdiction"]), ("Approval authority", s["authority"]),
        ("Last verified", format_date(s["last_verified"]) if s["last_verified"] else None)) if v)
    _md(f'<div class="go-detail-head"><span class="go-chip">{esc(s["category"])}</span><h2>{esc(s["name"])}</h2>'
        f'<p class="go-card-desc">{esc(s["description"])}</p><div class="go-meta">{meta}</div>{demo}</div>')

    result = None
    c1, c2, _ = st.columns([1, 1, 3])
    if c1.button("Apply now", key=f"{key}_apply", type="primary", use_container_width=True, disabled=not s["active"]):
        result = "apply"
    if c2.button("Back to services", key=f"{key}_back", use_container_width=True):
        result = "back"

    t = st.tabs(["Overview", "Benefits", "Eligibility", "Required documents", "How to apply", "Guideline", "FAQs"])
    with t[0]:
        _md(f'<p style="line-height:1.6">{esc(s["description"]) or "No overview has been added yet."}</p>')
    with t[1]:
        _md(_list_html(s["benefits"]))
    with t[2]:
        _md(_list_html(s["eligibility"]))
        _md(notice_html("Meeting these conditions does not guarantee approval. An officer reviews every application.", "info"))
    with t[3]:
        _md(_list_html(s["documents"]))
    with t[4]:
        _md(_list_html(s["procedure"], ordered=True))
    with t[5]:
        g = s["guideline"]
        lines = _as_list(g) or []
        _md(_list_html(lines) if lines else '<p style="color:#5B6B7F">No guideline reference has been recorded for this scheme.</p>')
    with t[6]:
        if s["faqs"]:
            for f in s["faqs"]:
                with st.expander(str(f.get("q") or f.get("question") or "Question")):
                    st.write(f.get("a") or f.get("answer") or "")
        else:
            _md('<p style="color:#5B6B7F">No frequently asked questions have been added yet.</p>')
    return result


def paginate(rows: Sequence[Any], page_size: int = 10, key: str = "page") -> list[Any]:
    """Keeps the dashboard fast with many applications: shows one page of rows at a time."""
    import streamlit as st

    total_pages = max(1, -(-len(rows) // page_size))
    if total_pages == 1:
        return list(rows)
    page = st.number_input(f"Page (1 to {total_pages})", min_value=1, max_value=total_pages, value=1, step=1, key=f"{key}_n")
    return list(rows[(int(page) - 1) * page_size: int(page) * page_size])


def render_login(*, error: str = "", key: str = "officer_login") -> dict[str, Any]:
    """Two-column officer sign-in. Returns {"submitted", "officer_id", "passcode", "back"}.

    Authentication itself stays in YOUR backend: check the returned values with your existing code.
    The password field is Streamlit's built-in password input, which has a show/hide control.
    """
    import streamlit as st

    out = {"submitted": False, "officer_id": "", "passcode": "", "back": False}
    left, right = st.columns([1.15, 1], gap="large")
    with left:
        with _container("login_visual"):
            _md(f'<div class="go-brand">{EMBLEM_SVG}<div><b>Govt Office AI</b><small>Officer administration portal</small></div></div>'
                '<h2>Secure Officer Access</h2>'
                '<p>Review applications, check documents and record decisions. Every action you take is logged against your officer ID.</p>')
    with right:
        with _container("login_card"):
            _md("<h3>Sign in</h3><p style='color:#5B6B7F;margin-top:-.4rem'>Use the credentials issued to you by your department.</p>")
            with st.form(key, clear_on_submit=False):
                officer_id = st.text_input("Officer ID", autocomplete="username")
                passcode = st.text_input("Password or passcode", type="password", autocomplete="current-password")
                submitted = st.form_submit_button("Sign in", type="primary", use_container_width=True)
            if error:
                st.error(error)
            _md('<div class="go-secure-note">Authorised use only. Do not share your credentials. Sessions end when you sign out.</div>')
            def return_to_citizen():
                st.session_state["active_tab"] = "Citizen Portal"

            out["back"] = st.button(
    "Return to Citizen Portal",
    key=f"{key}_back",
    use_container_width=True,
    on_click=return_to_citizen,
)
    out.update(submitted=submitted, officer_id=officer_id.strip(), passcode=passcode)
    return out


def render_tracking_search(key: str = "track") -> Optional[str]:
    """Tracking hero + reference search. Returns the reference number when the user searches, else None."""
    import streamlit as st

    with _container("track_hero"):
        _md("<h1>Track Your Application</h1><p>Stay informed about your government service application at every stage.</p>")
        with st.form(f"{key}_form"):
            c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
            ref = c1.text_input("Application reference number", placeholder="Enter the reference number from your receipt")
            go = c2.form_submit_button("Track application", type="primary", use_container_width=True)
    return ref.strip() if go and ref.strip() else None


def render_application_result(app: dict[str, Any], history: Sequence[dict[str, Any]], *, extra_html: str = "", key: str = "track") -> None:
    """Summary card + timeline + receipt download for one application."""
    import streamlit as st

    _md(f'<div class="go-sumcard">{application_summary_html(app)}</div>')
    if extra_html:
        _md(extra_html)
    _md(section_heading_html("Progress"))
    _md(timeline_html(build_timeline(history, app.get("status"))))
    st.download_button("Download receipt (HTML, printable)", data=receipt_html(app).encode("utf-8"),
                       file_name=f"receipt_{app.get('reference', 'application')}.html", mime="text/html", key=f"{key}_receipt")


def render_assistant(answer_fn: Callable[[str], str], key: str = "assistant") -> None:
    """Floating assistant panel. ``answer_fn(question) -> str`` is YOUR existing RAG/LLM function."""
    import streamlit as st

    hist_key = f"{key}_history"
    st.session_state.setdefault(hist_key, [])
    with _container("assistant_dock"):
        with st.popover("Ask the AI assistant"):
            st.markdown("**AI assistant**")
            st.caption("It explains schemes and requirements. It cannot approve or reject applications.")
            for role, text in st.session_state[hist_key][-8:]:
                with st.chat_message(role):
                    st.write(text)
            with st.form(f"{key}_form", clear_on_submit=True):
                q = st.text_area("Your question", height=80, placeholder="For example: What documents do I need for a scholarship?")
                ask = st.form_submit_button("Ask", type="primary", use_container_width=True)
            if ask and q.strip():
                st.session_state[hist_key].append(("user", q.strip()))
                try:
                    with st.spinner("Looking through the scheme guidelines..."):
                        reply = answer_fn(q.strip())
                except Exception as exc:  # show a safe message, never a stack trace
                    reply = f"The assistant could not answer right now ({type(exc).__name__}). Please try again in a moment."
                st.session_state[hist_key].append(("assistant", str(reply)))
                st.rerun()
            if st.session_state[hist_key] and st.button("Clear conversation", key=f"{key}_clear"):
                st.session_state[hist_key] = []
                st.rerun()


def footer_html() -> str:
    return ('<div class="go-footer"><b>Govt Office AI</b> - Unified Digital Government Services Portal.<br>'
            'This is a demonstration platform. It is not an official Government of India website, and preliminary assessments '
            'are not government decisions. Every application is decided by an authorised officer.</div>')


def render_footer() -> None:
    _md(footer_html())
