"""Page design: styles, the header and the sidebar brand. Colors and fonts are in .streamlit/config.toml."""
import streamlit as st

CSS = """<style>
[data-testid="stMainBlockContainer"] { padding-top: 1.6rem; max-width: 1480px; }
[data-testid="stHeader"] { background: transparent; }
[data-testid="stSidebarUserContent"] { padding-top: 0; }
[data-testid="stSidebar"] h2 { font-size: .72rem; font-weight: 700; letter-spacing: .12em; text-transform: uppercase;
                               color: #8E9AC0; padding: .9rem 0 .35rem; }
.icon { font-family: "Material Symbols Rounded"; font-weight: 400; font-style: normal; line-height: 1; text-transform: none;
        letter-spacing: normal; white-space: nowrap; font-feature-settings: "liga"; }

.brand { display: flex; align-items: center; gap: 11px; }
.brand .icon { display: grid; place-items: center; width: 38px; height: 38px; border-radius: 11px; font-size: 22px; color: #fff;
               background: linear-gradient(135deg, #6366F1, #22B8CF); }
.brand b { display: block; font-size: 15px; line-height: 1.25; }
.brand small { font-size: 12px; color: #8E9AC0; }

.hero { position: relative; overflow: hidden; display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
        gap: 16px 28px; padding: 26px 30px; border-radius: 22px; color: #fff;
        background: radial-gradient(circle at 88% -30%, rgba(34,184,207,.60), transparent 48%),
                    radial-gradient(circle at 52% 150%, rgba(129,92,246,.60), transparent 52%),
                    linear-gradient(120deg, #101735, #312E81);
        box-shadow: 0 18px 40px -18px rgba(49,46,129,.55); }
.hero h1 { margin: 0; padding: 0; font-size: 31px; font-weight: 700; letter-spacing: -.025em; line-height: 1.15; color: #fff; }
.hero p { margin: 7px 0 0; font-size: 15px; color: #CBD3F2; }
.hero-chips { display: flex; flex-wrap: wrap; gap: 8px; }
.hero-chips span { display: flex; align-items: center; gap: 6px; padding: 7px 13px; border-radius: 99px; font-size: 13px;
                   background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.2); }
.hero-chips .icon { padding: 0; border: 0; background: none; font-size: 17px; }

[data-testid="stTabs"] [role="tablist"] { gap: 4px; width: fit-content; padding: 4px; border-radius: 13px; background: #E8EBF4; }
[data-testid="stTabs"] [role="tab"] { height: 36px; padding: 0 18px; border-radius: 10px; }
[data-testid="stTabs"] [role="tab"]::after, [data-testid="stTabs"] [role="tab"]::before, .react-aria-SelectionIndicator { display: none !important; }
[data-testid="stTabs"] [role="tab"] p { font-weight: 600; }
[data-testid="stTabs"] [role="tab"][aria-selected="true"] { background: #fff; box-shadow: 0 1px 4px rgba(15,23,42,.14); }

.st-key-insight1 button, .st-key-insight2 button { min-height: 50px; transition: transform .15s, box-shadow .15s; }
.st-key-insight1 button p, .st-key-insight2 button p { font-weight: 600; }
.st-key-insight1 button:hover, .st-key-insight2 button:hover { transform: translateY(-1px); box-shadow: 0 8px 18px -8px rgba(79,70,229,.45); }
[class*="st-key-panel"] { background: #fff; border-radius: 20px; padding: 20px 22px; box-shadow: 0 1px 2px rgba(15,23,42,.05), 0 14px 32px -22px rgba(15,23,42,.28); }
.panel-title { display: flex; align-items: center; gap: 11px; }
.panel-title .icon { display: grid; place-items: center; flex: none; width: 36px; height: 36px; border-radius: 11px; font-size: 20px;
                     background: #EEF0FF; color: #4F46E5; }
.panel-title b { display: block; font-size: 17px; letter-spacing: -.01em; line-height: 1.25; }
.panel-title small { display: block; line-height: 1.4; font-size: 13px; color: #5B6785; }
@media (prefers-reduced-motion: reduce) { * { transition: none !important; } }
</style>"""


def styles():
    st.html(CSS)


def brand():
    st.html('<div class="brand"><span class="icon">local_police</span><div><b>Dispatch AI</b><small>Operations center</small></div></div>')


def hero(title: str, text: str, chips: list[tuple[str, str]]):
    """The page header. chips are (icon name, text) pairs."""
    tags = "".join(f'<span><i class="icon">{icon}</i>{label}</span>' for icon, label in chips)
    st.html(f'<div class="hero"><div><h1>{title}</h1><p>{text}</p></div><div class="hero-chips">{tags}</div></div>')


def panel_title(icon: str, title: str, text: str):
    st.html(f'<div class="panel-title"><span class="icon">{icon}</span><div><b>{title}</b><small>{text}</small></div></div>')
