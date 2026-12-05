"""Design system for Govt Office AI: tokens, shared CSS and theme injection.

Usage (once per page run, as early as possible in app.py):

    from ui.theme import inject_theme
    inject_theme()

All styling is scoped to Streamlit's stable ``st.container(key=...)`` classes
(``.st-key-<key>``) and to our own ``.go-*`` classes, so it does not depend on
Streamlit's auto-generated class names.
"""
from __future__ import annotations

import base64
import mimetypes
from functools import lru_cache
from pathlib import Path
from typing import Optional

ROOT = Path(__file__).resolve().parent.parent
IMAGES_DIR = ROOT / "assets" / "images"

# --------------------------------------------------------------------------
# Design tokens
# --------------------------------------------------------------------------
TOKENS = {
    # brand
    "navy": "#0B2545",
    "navy_700": "#13315C",
    "navy_900": "#071A33",
    "gold": "#C9972B",
    "gold_dark": "#8A6414",      # gold used for TEXT on light backgrounds (AA contrast)
    "gold_soft": "#F6E9C8",
    # surfaces
    "ivory": "#FAF7F0",
    "paper": "#FFFFFF",
    "line": "#E3DED2",
    # text
    "ink": "#14213D",
    "slate": "#5B6B7F",
    # status tones (each has a foreground and a soft background)
    "success": "#1E7B4F", "success_bg": "#E4F3EB",
    "warn": "#8F5200", "warn_bg": "#FCEFD9",
    "danger": "#B3261E", "danger_bg": "#FBE6E4",
    "info": "#1D5FA8", "info_bg": "#E3EEFA",
    "neutral": "#4A5568", "neutral_bg": "#ECEFF3",
    # shape
    "radius": "8px",
    "radius_lg": "14px",
    "shadow": "0 1px 2px rgba(11,37,69,.06), 0 6px 18px rgba(11,37,69,.07)",
    "shadow_lg": "0 12px 36px rgba(11,37,69,.18)",
}

FONT_SANS = ("'Noto Sans','Noto Sans Tamil','Noto Sans Devanagari','Noto Sans Telugu',"
             "'Noto Sans Bengali','Segoe UI',system-ui,-apple-system,Roboto,Arial,sans-serif")
FONT_SERIF = ("'Noto Serif','Noto Serif Tamil','Noto Serif Devanagari','Source Serif 4',"
              "Georgia,'Times New Roman',serif")

# Optional web font. The UI works without it (falls back to system fonts), so a
# failed download never breaks the page.
FONT_IMPORT = ("@import url('https://fonts.googleapis.com/css2?family=Noto+Sans:wght@400;500;600;700"
               "&family=Noto+Serif:wght@600;700&display=swap');")

TEXT_SCALES = {"Standard": 100, "Large": 115, "Extra large": 130}

_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".svg")


# --------------------------------------------------------------------------
# Image helpers (local files only - never a remote URL at runtime)
# --------------------------------------------------------------------------
@lru_cache(maxsize=16)
def _data_uri_cached(path_str: str, mtime: float) -> str:
    path = Path(path_str)
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(path.read_bytes()).decode('ascii')}"


def image_data_uri(name: str, fallback: Optional[str] = None) -> Optional[str]:
    """Return a data: URI for assets/images/<name>.<ext>, or for <fallback>, or None."""
    for candidate in (name, fallback):
        if not candidate:
            continue
        for ext in _EXTS:
            p = IMAGES_DIR / f"{candidate}{ext}"
            if p.is_file():
                return _data_uri_cached(str(p), p.stat().st_mtime)
    return None


# --------------------------------------------------------------------------
# CSS
# --------------------------------------------------------------------------
_CSS = r"""
:root{
  --go-navy:{{navy}}; --go-navy-700:{{navy_700}}; --go-navy-900:{{navy_900}};
  --go-gold:{{gold}}; --go-gold-dark:{{gold_dark}}; --go-gold-soft:{{gold_soft}};
  --go-ivory:{{ivory}}; --go-paper:{{paper}}; --go-line:{{line}};
  --go-ink:{{ink}}; --go-slate:{{slate}};
  --go-radius:{{radius}}; --go-radius-lg:{{radius_lg}};
  --go-shadow:{{shadow}}; --go-shadow-lg:{{shadow_lg}};
  --go-font:{{font_sans}}; --go-serif:{{font_serif}};
  --go-scale:{{scale}};
  --go-hero-image:{{hero_image}};
  --go-login-image:{{login_image}};
}
html{font-size:calc(16px * var(--go-scale));}
.stApp{background:var(--go-ivory);color:var(--go-ink);font-family:var(--go-font);}
.stApp p,.stApp li,.stApp label,.stApp span,.stApp div{font-family:var(--go-font);}
header[data-testid="stHeader"]{background:transparent;}
#MainMenu,footer{visibility:hidden;}
.block-container{max-width:1200px;padding-top:1rem;padding-bottom:6rem;}
.stApp h1,.stApp h2,.stApp h3{font-family:var(--go-serif);color:var(--go-navy);letter-spacing:-.01em;}
.stApp h4,.stApp h5{color:var(--go-navy);font-family:var(--go-font);font-weight:600;}
.sr-only{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap;}

/* keyboard focus is always visible */
.stApp :focus-visible{outline:3px solid var(--go-gold)!important;outline-offset:2px!important;border-radius:4px;}

/* ---- buttons ---------------------------------------------------------- */
.stApp .stButton>button,.stApp .stDownloadButton>button,.stApp [data-testid="stFormSubmitButton"]>button{
  border-radius:var(--go-radius);border:1.5px solid var(--go-navy);background:var(--go-paper);color:var(--go-navy);
  font-weight:600;min-height:2.75rem;padding:.45rem 1.1rem;transition:background .15s,color .15s;}
.stApp .stButton>button:hover,.stApp .stDownloadButton>button:hover{background:var(--go-navy);color:#fff;border-color:var(--go-navy);}
.stApp .stButton>button[kind="primary"],.stApp [data-testid="stFormSubmitButton"]>button[kind="primaryFormSubmit"],
.stApp .stButton>button[data-testid="stBaseButton-primary"]{background:var(--go-navy);color:#fff;border-color:var(--go-navy);}
.stApp .stButton>button[kind="primary"]:hover,.stApp .stButton>button[data-testid="stBaseButton-primary"]:hover{background:var(--go-navy-700);}

/* ---- form controls ---------------------------------------------------- */
.stApp [data-baseweb="input"],.stApp [data-baseweb="select"]>div,.stApp [data-baseweb="textarea"]{
  border-radius:var(--go-radius);background:var(--go-paper);}
.stApp label{color:var(--go-ink);font-weight:600;}

/* ---- top bar ---------------------------------------------------------- */
.st-key-topbar{background:var(--go-navy);border-radius:var(--go-radius-lg);padding:.6rem 1rem;margin-bottom:1rem;
  box-shadow:var(--go-shadow);border-bottom:3px solid var(--go-gold);}
.go-brand{display:flex;align-items:center;gap:.7rem;color:#fff;min-height:2.75rem;}
.go-brand svg{flex:none;}
.go-brand b{font-family:var(--go-serif);font-size:1.2rem;line-height:1.1;display:block;color:#fff;}
.go-brand small{display:block;color:#C8D3E6;font-size:.78rem;line-height:1.2;}
.st-key-topbar label,.st-key-topbar p{color:#fff;}
.st-key-nav_desktop [role="radiogroup"]{gap:.25rem;flex-wrap:nowrap;justify-content:center;}
.st-key-nav_desktop [role="radiogroup"]>label,.st-key-nav_mobile [role="radiogroup"]>label{
  padding:.5rem .9rem;border-radius:var(--go-radius);cursor:pointer;border:1px solid transparent;}
.st-key-nav_desktop [role="radiogroup"]>label{color:#E6ECF7;}
.st-key-nav_desktop [role="radiogroup"]>label>div:first-child,.st-key-nav_mobile [role="radiogroup"]>label>div:first-child{display:none;}
.st-key-nav_desktop [role="radiogroup"]>label p{color:#E6ECF7;font-weight:600;margin:0;}
.st-key-nav_desktop [role="radiogroup"]>label:hover{background:rgba(255,255,255,.1);}
.st-key-nav_desktop [role="radiogroup"]>label:has(input:checked){background:var(--go-gold);border-color:var(--go-gold);}
.st-key-nav_desktop [role="radiogroup"]>label:has(input:checked) p{color:var(--go-navy-900);}
.st-key-menu_mobile{display:none;}
.st-key-nav_mobile [role="radiogroup"]>label:has(input:checked){background:var(--go-gold-soft);}
.st-key-topbar [data-testid="stPopover"]>button,.st-key-topbar .stButton>button{background:transparent;color:#fff;border-color:rgba(255,255,255,.5);}
.st-key-topbar [data-testid="stPopover"]>button:hover{background:rgba(255,255,255,.12);color:#fff;}
@media (max-width:820px){
  .st-key-nav_desktop{display:none;}
  .st-key-menu_mobile{display:block;}
}

/* ---- hero ------------------------------------------------------------- */
.st-key-hero{position:relative;border-radius:var(--go-radius-lg);color:#fff;overflow:hidden;
  padding:clamp(28px,6vw,76px) clamp(18px,5vw,64px);min-height:clamp(380px,52vh,520px);
  background-color:var(--go-navy-900);
  background-image:linear-gradient(100deg,rgba(7,26,51,.94) 0%,rgba(7,26,51,.80) 42%,rgba(7,26,51,.30) 100%),
                   var(--go-hero-image),
                   linear-gradient(135deg,var(--go-navy-900),var(--go-navy-700));
  background-size:cover,cover,cover;background-position:center,center right,center;background-repeat:no-repeat;
  box-shadow:var(--go-shadow-lg);}
.st-key-hero h1{color:#fff;font-size:clamp(2rem,5vw,3.4rem);line-height:1.08;margin:0 0 .6rem;max-width:16ch;}
.st-key-hero p,.st-key-hero label{color:#E6ECF7;}
.go-hero-rule{width:64px;height:4px;background:var(--go-gold);border-radius:2px;margin:.2rem 0 1rem;}
.go-hero-lead{font-size:1.1rem;max-width:52ch;line-height:1.55;margin-bottom:1.2rem;}
.go-hero-trust{display:flex;flex-wrap:wrap;gap:.4rem 1.4rem;margin-top:1.1rem;font-size:.92rem;color:#D4DDEC;}
.go-hero-trust span::before{content:"\2713\00a0";color:var(--go-gold);font-weight:700;}
.go-hero-cta{display:inline-block;background:var(--go-gold);color:var(--go-navy-900)!important;font-weight:700;
  padding:.7rem 1.3rem;border-radius:var(--go-radius);text-decoration:none!important;margin-top:.9rem;}
.go-hero-cta:hover{background:#DDAE46;}
.st-key-hero [data-baseweb="input"]{background:#fff;border:0;}
.st-key-hero input{color:var(--go-ink)!important;font-size:1.05rem;}
.st-key-hero [data-testid="stWidgetLabel"] p{color:#fff;}

/* ---- section headings -------------------------------------------------- */
.go-section{margin:2.2rem 0 .8rem;}
.go-section h2{margin:0;font-size:clamp(1.4rem,2.6vw,1.9rem);}
.go-section p{margin:.3rem 0 0;color:var(--go-slate);max-width:70ch;}
.go-section::after{content:"";display:block;width:48px;height:3px;background:var(--go-gold);margin-top:.6rem;border-radius:2px;}

/* ---- category filter chips -------------------------------------------- */
.st-key-cat_filter [role="radiogroup"]{gap:.4rem;flex-wrap:wrap;}
.st-key-cat_filter [role="radiogroup"]>label{background:var(--go-paper);border:1px solid var(--go-line);border-radius:999px;padding:.3rem .95rem;cursor:pointer;}
.st-key-cat_filter [role="radiogroup"]>label>div:first-child{display:none;}
.st-key-cat_filter [role="radiogroup"]>label p{margin:0;font-weight:600;color:var(--go-navy);}
.st-key-cat_filter [role="radiogroup"]>label:has(input:checked){background:var(--go-navy);border-color:var(--go-navy);}
.st-key-cat_filter [role="radiogroup"]>label:has(input:checked) p{color:#fff;}

/* ---- cards ------------------------------------------------------------- */
.st-key-card_host{display:contents;}
[class*="st-key-scheme_card_"]{background:var(--go-paper);border:1px solid var(--go-line);border-radius:var(--go-radius-lg);
  padding:1.1rem 1.1rem .9rem;box-shadow:var(--go-shadow);height:100%;}
.go-card-top{display:flex;align-items:center;gap:.6rem;margin-bottom:.55rem;}
.go-ico{width:38px;height:38px;border-radius:10px;background:var(--go-gold-soft);color:var(--go-gold-dark);display:grid;place-items:center;flex:none;}
.go-ico svg{width:20px;height:20px;}
.go-chip{display:inline-block;font-size:.8rem;font-weight:600;color:var(--go-navy);background:#E9EEF7;border-radius:999px;padding:.12rem .6rem;}
.go-card-title{font-family:var(--go-serif);font-size:1.15rem;font-weight:700;color:var(--go-navy);line-height:1.25;margin:.1rem 0 .35rem;}
.go-card-desc{color:var(--go-slate);font-size:.95rem;line-height:1.5;margin:0 0 .5rem;}
.go-card-elig{font-size:.88rem;color:var(--go-ink);background:var(--go-ivory);border-left:3px solid var(--go-gold);padding:.4rem .6rem;border-radius:0 6px 6px 0;margin:.4rem 0 .6rem;}
/* Equal-height scheme cards */
[class*="st-key-scheme_card_"] {
    height: 100%;
    min-height: 360px;
    display: flex;
    flex-direction: column;
}

[class*="st-key-scheme_card_"] > div {
    display: flex;
    flex-direction: column;
    flex: 1;
}

.go-card-desc {
    min-height: 4.5rem;
}

.go-card-elig {
    min-height: 3.5rem;
}
.go-card-elig b{color:var(--go-navy);}

/* ---- status + priority badges ------------------------------------------ */
.go-badge{display:inline-flex;align-items:center;gap:.35rem;font-weight:700;font-size:.82rem;padding:.2rem .65rem;border-radius:999px;border:1px solid currentColor;white-space:nowrap;}
.go-badge i{font-style:normal;font-size:.8em;}
.go-tone-success{color:{{success}};background:{{success_bg}};}
.go-tone-warn{color:{{warn}};background:{{warn_bg}};}
.go-tone-danger{color:{{danger}};background:{{danger_bg}};}
.go-tone-info{color:{{info}};background:{{info_bg}};}
.go-tone-neutral{color:{{neutral}};background:{{neutral_bg}};}

/* ---- notices ------------------------------------------------------------ */
.go-notice{border-radius:var(--go-radius);padding:.7rem .95rem;margin:.6rem 0;font-size:.95rem;border:1px solid;}
.go-notice.demo{background:{{warn_bg}};color:{{warn}};border-color:#E8C48A;}
.go-notice.info{background:{{info_bg}};color:{{info}};border-color:#B7D2EE;}

/* ---- detail page -------------------------------------------------------- */
.go-detail-head{background:var(--go-paper);border:1px solid var(--go-line);border-radius:var(--go-radius-lg);padding:1.3rem 1.4rem;box-shadow:var(--go-shadow);margin-bottom:1rem;}
.go-detail-head h2{margin:.3rem 0 .4rem;}
.go-meta{display:flex;flex-wrap:wrap;gap:.3rem 1.6rem;color:var(--go-slate);font-size:.92rem;}
.go-meta b{color:var(--go-ink);}
.go-list{margin:.2rem 0 0;padding-left:1.2rem;}
.go-list li{margin:.35rem 0;line-height:1.5;}
.go-steps{counter-reset:s;list-style:none;padding:0;margin:.2rem 0 0;}
.go-steps li{counter-increment:s;position:relative;padding:.1rem 0 .9rem 2.6rem;line-height:1.5;}
.go-steps li::before{content:counter(s);position:absolute;left:0;top:0;width:1.8rem;height:1.8rem;border-radius:50%;background:var(--go-navy);color:#fff;display:grid;place-items:center;font-weight:700;font-size:.9rem;}
.stApp [data-baseweb="tab-list"]{gap:.25rem;border-bottom:2px solid var(--go-line);}
.stApp [data-baseweb="tab"]{font-weight:600;color:var(--go-slate);padding:.6rem 1rem;}
.stApp [data-baseweb="tab"][aria-selected="true"]{color:var(--go-navy);}
.stApp [data-baseweb="tab-highlight"]{background:var(--go-gold);height:3px;}

/* ---- KPI + ageing + donut ----------------------------------------------- */
.go-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:1rem;margin:.6rem 0 1rem;}
.go-kpi{background:var(--go-paper);border:1px solid var(--go-line);border-radius:var(--go-radius-lg);padding:1rem 1.1rem;box-shadow:var(--go-shadow);border-top:4px solid currentColor;min-height:112px;}
.go-kpi .lbl{display:flex;align-items:center;gap:.5rem;color:var(--go-slate);font-weight:600;font-size:.92rem;}
.go-kpi .lbl svg{width:18px;height:18px;}
.go-kpi .val{font-family:var(--go-serif);font-size:2.2rem;font-weight:700;color:var(--go-navy);line-height:1.1;margin-top:.35rem;}
.go-kpi .sub{color:var(--go-slate);font-size:.82rem;}
.go-panel{background:var(--go-paper);border:1px solid var(--go-line);border-radius:var(--go-radius-lg);padding:1.1rem 1.2rem;box-shadow:var(--go-shadow);}
.go-panel h3{margin:0 0 .6rem;font-size:1.15rem;}
.go-donut{display:flex;gap:1.4rem;align-items:center;flex-wrap:wrap;}
.go-donut svg{width:190px;height:190px;flex:none;}
.go-legend{list-style:none;margin:0;padding:0;flex:1;min-width:180px;}
.go-legend li{display:flex;align-items:center;gap:.55rem;padding:.28rem 0;border-bottom:1px dashed var(--go-line);font-size:.95rem;}
.go-legend .sw{width:12px;height:12px;border-radius:3px;flex:none;}
.go-legend .n{margin-left:auto;font-weight:700;color:var(--go-navy);}
.go-ageing{display:grid;grid-template-columns:repeat(2,1fr);gap:.8rem;}
.go-age{border:1px solid var(--go-line);border-radius:var(--go-radius);padding:.8rem .9rem;background:var(--go-ivory);}
.go-age .val{font-family:var(--go-serif);font-size:1.7rem;font-weight:700;color:var(--go-navy);}
.go-age .lbl{font-weight:600;font-size:.9rem;}
.go-age .sub{font-size:.8rem;color:var(--go-slate);}

/* ---- tables --------------------------------------------------------------- */
.go-table-wrap{overflow-x:auto;border:1px solid var(--go-line);border-radius:var(--go-radius);background:var(--go-paper);}
.go-table{width:100%;border-collapse:collapse;font-size:.93rem;min-width:620px;}
.go-table th{background:var(--go-navy);color:#fff;text-align:left;font-weight:600;padding:.65rem .8rem;position:sticky;top:0;}
.go-table td{padding:.6rem .8rem;border-top:1px solid var(--go-line);vertical-align:top;}
.go-table tbody tr:nth-child(even){background:#FBF9F3;}
.go-empty{border:2px dashed var(--go-line);border-radius:var(--go-radius-lg);padding:2rem 1rem;text-align:center;color:var(--go-slate);background:var(--go-paper);}
.go-empty b{display:block;color:var(--go-navy);font-size:1.05rem;margin-bottom:.2rem;}

/* ---- application review ---------------------------------------------------- */
.go-appgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:.7rem 1.2rem;margin:.2rem 0 .8rem;}
.go-appgrid dt{font-size:.8rem;color:var(--go-slate);font-weight:600;margin:0;}
.go-appgrid dd{margin:.1rem 0 0;font-weight:600;color:var(--go-ink);}
.go-sub{font-family:var(--go-serif);color:var(--go-navy);font-weight:700;font-size:1.02rem;margin:1rem 0 .3rem;padding-bottom:.25rem;border-bottom:2px solid var(--go-line);}
.stApp [data-testid="stExpander"]{background:var(--go-paper);border:1px solid var(--go-line);border-radius:var(--go-radius);box-shadow:var(--go-shadow);}
.stApp [data-testid="stExpander"] summary p{font-weight:600;color:var(--go-navy);}

/* ---- login ------------------------------------------------------------------ */
.st-key-login_visual{border-radius:var(--go-radius-lg);color:#fff;padding:2.2rem 2rem;min-height:560px;display:flex;flex-direction:column;justify-content:flex-end;
  background-color:var(--go-navy-900);
  background-image:linear-gradient(180deg,rgba(7,26,51,.35) 0%,rgba(7,26,51,.9) 100%),var(--go-login-image),linear-gradient(135deg,var(--go-navy-900),var(--go-navy-700));
  background-size:cover,cover,cover;background-position:center;}
.st-key-login_visual h2{color:#fff;margin:.8rem 0 .4rem;font-size:clamp(1.6rem,3vw,2.2rem);}
.st-key-login_visual p{color:#DCE5F3;max-width:44ch;line-height:1.55;}
.st-key-login_card{background:var(--go-paper);border:1px solid var(--go-line);border-radius:var(--go-radius-lg);padding:2rem 1.8rem;box-shadow:var(--go-shadow-lg);}
.st-key-login_card h3{margin-top:0;}
.go-secure-note{font-size:.85rem;color:var(--go-slate);border-top:1px solid var(--go-line);margin-top:1rem;padding-top:.7rem;}
@media (max-width:820px){.st-key-login_visual{min-height:200px;padding:1.2rem;}}

/* ---- tracking timeline --------------------------------------------------------- */
.st-key-track_hero{background:var(--go-navy);color:#fff;border-radius:var(--go-radius-lg);padding:clamp(22px,4vw,44px);border-bottom:4px solid var(--go-gold);box-shadow:var(--go-shadow);}
.st-key-track_hero h1{color:#fff;margin:0 0 .3rem;font-size:clamp(1.7rem,3.6vw,2.4rem);}
.st-key-track_hero p,.st-key-track_hero label{color:#DCE5F3;}
.go-sumcard{background:var(--go-paper);border:1px solid var(--go-line);border-radius:var(--go-radius-lg);padding:1.2rem 1.4rem;box-shadow:var(--go-shadow);margin:1rem 0;}
.go-tl{list-style:none;margin:1rem 0;padding:0;display:grid;grid-auto-flow:column;grid-auto-columns:1fr;gap:0;}
.go-tl li{position:relative;text-align:center;padding:0 .5rem;}
.go-tl li::before{content:"";position:absolute;top:17px;left:-50%;width:100%;height:4px;background:var(--go-line);z-index:0;}
.go-tl li:first-child::before{display:none;}
.go-tl li.done::before,.go-tl li.current::before{background:var(--go-navy);}
.go-dot{position:relative;z-index:1;width:36px;height:36px;border-radius:50%;margin:0 auto .5rem;display:grid;place-items:center;font-weight:700;border:3px solid var(--go-line);background:var(--go-paper);color:var(--go-slate);}
.go-tl li.done .go-dot{background:var(--go-navy);border-color:var(--go-navy);color:#fff;}
.go-tl li.current .go-dot{background:var(--go-gold);border-color:var(--go-navy);color:var(--go-navy-900);box-shadow:0 0 0 4px var(--go-gold-soft);}
.go-tl b{display:block;color:var(--go-navy);font-size:.93rem;}
.go-tl time{display:block;color:var(--go-slate);font-size:.8rem;}
.go-tl .note{color:var(--go-ink);font-size:.82rem;margin-top:.2rem;}
@media (max-width:720px){
  .go-tl{grid-auto-flow:row;grid-auto-columns:auto;}
  .go-tl li{text-align:left;padding:0 0 1.2rem 3.2rem;}
  .go-tl li::before{top:0;left:17px;width:4px;height:100%;}
  .go-tl li:first-child::before{display:block;top:18px;}
  .go-tl li:last-child::before{height:18px;}
  .go-dot{position:absolute;left:0;top:0;margin:0;}
}

/* ---- AI assistant dock ------------------------------------------------------------- */
.st-key-assistant_dock{position:fixed;right:20px;bottom:20px;z-index:999;width:auto;}
.st-key-assistant_dock [data-testid="stPopover"]>button{background:var(--go-navy);color:#fff;border:2px solid var(--go-gold);box-shadow:var(--go-shadow-lg);border-radius:999px;min-height:3rem;padding:.5rem 1.2rem;}
.st-key-assistant_dock [data-testid="stPopover"]>button:hover{background:var(--go-navy-700);color:#fff;}
@media (max-width:600px){.st-key-assistant_dock{right:10px;bottom:10px;}}

/* ---- footer -------------------------------------------------------------------------- */
.go-footer{margin-top:3rem;padding:1.4rem 1.2rem;background:var(--go-navy);color:#C8D3E6;border-radius:var(--go-radius-lg);border-top:4px solid var(--go-gold);font-size:.9rem;line-height:1.6;}
.go-footer b{color:#fff;}

@media (prefers-reduced-motion:reduce){*{transition:none!important;animation:none!important;scroll-behavior:auto!important;}}
{{contrast}}
"""

_HIGH_CONTRAST = r"""
.stApp{background:#FFFFFF;color:#000;}
.stApp p,.stApp li,.stApp label,.stApp span{color:#000;}
.go-card-desc,.go-meta,.go-section p,.go-kpi .lbl,.go-kpi .sub,.go-age .sub,.go-appgrid dt{color:#1A1A1A!important;}
[class*="st-key-scheme_card_"],.go-panel,.go-kpi,.go-sumcard,.go-detail-head,.st-key-login_card{border:2px solid #000;box-shadow:none;}
.st-key-topbar,.go-footer{background:#000;}
.st-key-hero{background-image:linear-gradient(0deg,rgba(0,0,0,.88),rgba(0,0,0,.88)),var(--go-hero-image);}
.st-key-hero h1,.st-key-hero p,.go-hero-lead{color:#fff!important;}
.go-chip{background:#000;color:#fff;}
.go-table th{background:#000;}
.stApp :focus-visible{outline:4px solid #FFB000!important;}
"""


def build_css(text_scale: int = 100, high_contrast: bool = False) -> str:
    """Return the full stylesheet as one string (pure function - easy to test)."""
    hero = image_data_uri("hero")
    login = image_data_uri("login", fallback="hero")
    values = dict(TOKENS)
    values.update(
        font_sans=FONT_SANS,
        font_serif=FONT_SERIF,
        scale=f"{max(80, min(int(text_scale), 160)) / 100:.2f}",
        hero_image=f'url("{hero}")' if hero else "none",
        login_image=f'url("{login}")' if login else "none",
        contrast=_HIGH_CONTRAST if high_contrast else "",
    )
    css = _CSS
    for key, val in values.items():
        css = css.replace("{{" + key + "}}", str(val))
    # Streamlit renders <style> through Markdown: blank lines would end the HTML block.
    css = "\n".join(line for line in css.splitlines() if line.strip())
    return FONT_IMPORT + "\n" + css


def inject_theme() -> None:
    """Inject the stylesheet. Call once at the top of every script run."""
    import streamlit as st

    scale = TEXT_SCALES.get(st.session_state.get("ui_text_scale_label", "Standard"), 100)
    contrast = bool(st.session_state.get("ui_high_contrast", False))
    st.markdown(f"<style>{build_css(scale, contrast)}</style>", unsafe_allow_html=True)
