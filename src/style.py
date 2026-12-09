"""Système visuel « bento » : fond crème, sidebar noire, cartes pastel mates sans bordure."""

# Fonds et encre
CREME = "#F6F3EC"        # fond de page
SABLE = "#EBE7DD"        # cartes neutres, lignes de liste
NOIR = "#141414"         # texte, traits, sidebar
GRIS_SIDEBAR = "#8E8E93"
ENCRE_DOUCE = "rgba(20, 20, 20, 0.62)"   # sous-libellés (toujours de l'encre, jamais un gris fade)
GRILLE = "rgba(20, 20, 20, 0.09)"

# Cartes bento
JAUNE = "#F3D36B"
ROSE = "#F4B8DA"
VERT = "#9CAF74"
BLEU = "#A8C0EB"

# Sémantique (une hausse est une mauvaise nouvelle pour l'automobiliste)
UP = "#B4325F"           # rose foncé
DOWN = "#4E6B2F"         # olive foncé
ACCENT = NOIR

# Couleur de trait par carburant : versions profondes de la palette pastel, lisibles sur crème
CARBURANTS = {
    "Gazole": "#141414",
    "E10": "#5B7A3A",
    "SP95": "#B0892E",
    "SP98": "#4A67A8",
    "E85": "#C0568F",
    "GPLc": "#7A6A9C",
}
ORDRE = list(CARBURANTS)
FOSSILES = ["Gazole", "E10", "SP95", "SP98"]
ALTERNATIFS = ["E85", "GPLc"]

# Échelle des prix : moins cher (olive) -> crème -> plus cher (rose)
ECHELLE_PRIX = [
    [0.00, "#5E7A3A"],
    [0.25, "#9CAF74"],
    [0.50, "#F3EBD3"],
    [0.75, "#F4B8DA"],
    [1.00, "#C2558F"],
]


def couleur(carburant: str) -> str:
    return CARBURANTS.get(carburant, NOIR)


def rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r}, {g}, {b}, {alpha})"


CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');

html, body, .stApp, [class*="css"], .stMarkdown, button, input, select, textarea, label, p, span, div {{
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
}}
/* les icônes Material gardent leur police */
span[data-testid="stIconMaterial"], .material-symbols-rounded {{ font-family: 'Material Symbols Rounded' !important; }}

.stApp {{ background: {CREME}; }}
.block-container {{ padding-top: 1.8rem; padding-bottom: 3rem; max-width: 1320px; }}
header[data-testid="stHeader"] {{ background: transparent; }}
#MainMenu, footer {{ visibility: hidden; }}

/* ================= SIDEBAR ================= */
section[data-testid="stSidebar"] {{ background: {NOIR}; border-right: none; }}
section[data-testid="stSidebar"] > div {{ padding-top: 1.2rem; }}
.sb-logo {{ display: flex; align-items: center; gap: .65rem; margin: .2rem 0 1.8rem; }}
.sb-mark {{ width: 34px; height: 34px; border-radius: 11px; background: {JAUNE}; display: grid; place-items: center; }}
.sb-name {{ color: {CREME}; font-size: 1.45rem; font-weight: 800; letter-spacing: -.03em; }}
.sb-label {{ color: {GRIS_SIDEBAR}; font-size: .74rem; font-weight: 600; margin: 1.3rem 0 .45rem .15rem; }}
.sb-foot {{ color: {GRIS_SIDEBAR}; font-size: .74rem; line-height: 1.55; margin-top: 1.6rem;
           padding-top: 1rem; border-top: 1px solid #2A2A2A; }}
.sb-foot b {{ color: {CREME}; font-weight: 600; }}
.sb-dot {{ display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: {VERT}; margin-right: .35rem; }}

/* navigation : le radio devient une pile de pilules */
section[data-testid="stSidebar"] div[role="radiogroup"] {{ gap: .25rem; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label {{
    width: 100%; margin: 0; padding: .55rem .8rem; border-radius: 999px; cursor: pointer;
    transition: background .15s ease; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label > div > div:first-child:not([data-testid]) {{ display: none; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label p {{ color: {CREME}; font-size: .9rem; font-weight: 500; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {{ background: #232323; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {{ background: {CREME}; }}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {{ color: {NOIR}; font-weight: 700; }}

/* filtres en mode sombre */
section[data-testid="stSidebar"] label[data-testid="stWidgetLabel"] p {{
    color: {GRIS_SIDEBAR}; font-size: .74rem; font-weight: 600; }}
section[data-testid="stSidebar"] div[data-baseweb="select"] > div {{ background: #232323; border: none; border-radius: 14px; }}
section[data-testid="stSidebar"] [data-testid="stPills"] button {{ border-radius: 999px; }}

/* ================= EN-TÊTE ================= */
.hd {{ display: flex; justify-content: space-between; align-items: flex-start; gap: 1rem; flex-wrap: wrap; margin-bottom: 1.3rem; }}
.hd-title {{ font-size: 2.35rem; font-weight: 800; letter-spacing: -.035em; color: {NOIR}; line-height: 1.08; }}
.hd-sub {{ color: {NOIR}; opacity: .72; font-size: .95rem; margin-top: .45rem; max-width: 64ch; line-height: 1.5; }}
.hd-pill {{ background: {SABLE}; color: {NOIR}; border-radius: 999px; padding: .45rem .95rem; font-size: .82rem; font-weight: 600; white-space: nowrap; }}

/* ================= BENTO ================= */
div[class*="st-key-bento-"] {{ border-radius: 24px; padding: 24px 24px 18px !important; gap: .4rem; height: 100%; }}
/* cartes d'une même ligne à la même hauteur */
div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"] > div[data-testid="stLayoutWrapper"]:has(> div[class*="st-key-bento-"]),
div[data-testid="stColumn"] > div[data-testid="stVerticalBlock"] > div[data-testid="stLayoutWrapper"]:has(> div[class*="st-key-carte-"]) {{ flex: 1; }}
div[class*="st-key-bento-jaune-"] {{ background: {JAUNE}; }}
div[class*="st-key-bento-rose-"] {{ background: {ROSE}; }}
div[class*="st-key-bento-vert-"] {{ background: {VERT}; }}
div[class*="st-key-bento-bleu-"] {{ background: {BLEU}; }}
div[class*="st-key-carte-"] {{ background: {SABLE}; border-radius: 24px; padding: 22px 24px 16px !important; height: 100%; }}

.b-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: .6rem; }}
.b-title {{ font-size: 1.12rem; font-weight: 700; color: {NOIR}; letter-spacing: -.02em; }}
.b-tag {{ font-size: .74rem; font-weight: 600; color: {NOIR}; background: rgba(255,255,255,.45);
         padding: .2rem .6rem; border-radius: 999px; white-space: nowrap; }}
.b-stats {{ display: flex; gap: 1.4rem 1.8rem; flex-wrap: wrap; margin: .9rem 0 .5rem; }}
.b-stat {{ min-width: 0; }}
.b-val {{ font-size: 1.55rem; font-weight: 800; color: {NOIR}; letter-spacing: -.035em; line-height: 1.1;
         font-variant-numeric: tabular-nums; }}
.b-val.xl {{ font-size: 2.5rem; }}
.b-unit {{ font-size: .85rem; font-weight: 600; margin-left: .15rem; }}
.b-lab {{ font-size: .68rem; font-weight: 700; color: {ENCRE_DOUCE}; text-transform: uppercase; letter-spacing: .06em; margin-top: .25rem; }}
.b-note {{ font-size: .78rem; color: {NOIR}; opacity: .72; margin-top: .55rem; line-height: 1.45; }}

/* ================= SECTIONS ================= */
.sec-title {{ font-size: 1.35rem; font-weight: 800; letter-spacing: -.03em; color: {NOIR}; margin: 1.6rem 0 .2rem; }}
.sec-text {{ color: {NOIR}; opacity: .7; font-size: .9rem; margin-bottom: .8rem; max-width: 76ch; line-height: 1.5; }}
.c-title {{ font-size: 1.02rem; font-weight: 700; color: {NOIR}; letter-spacing: -.02em; }}
.c-sub {{ font-size: .8rem; color: {NOIR}; opacity: .65; margin-top: .1rem; }}

/* liste de stations en pilules */
.row {{ display: grid; grid-template-columns: 34px 1fr auto auto; align-items: center; gap: .8rem;
       background: {CREME}; border-radius: 999px; padding: .5rem .55rem .5rem .6rem; margin-bottom: .45rem; }}
.row-rank {{ width: 34px; height: 34px; border-radius: 50%; background: {SABLE}; display: grid; place-items: center;
            font-size: .8rem; font-weight: 700; color: {NOIR}; }}
.row-name {{ font-size: .9rem; font-weight: 700; color: {NOIR}; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.row-addr {{ font-size: .76rem; color: {NOIR}; opacity: .62; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.row-tag {{ font-size: .72rem; font-weight: 600; color: {NOIR}; background: {SABLE}; padding: .25rem .65rem; border-radius: 999px; }}
.row-price {{ font-size: .86rem; font-weight: 700; color: {CREME}; background: {NOIR}; padding: .45rem .9rem; border-radius: 999px;
             font-variant-numeric: tabular-nums; white-space: nowrap; }}
.row-price.best {{ background: {JAUNE}; color: {NOIR}; }}

/* décomposition du prix */
.split-grid {{ display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .6rem; margin-top: .7rem; }}
@media (max-width: 900px) {{ .split-grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} }}
.split {{ border-radius: 18px; padding: .8rem .9rem; }}
.split-name {{ font-size: .76rem; font-weight: 600; color: {NOIR}; }}
.split-val {{ font-size: 1.3rem; font-weight: 800; color: {NOIR}; letter-spacing: -.03em; font-variant-numeric: tabular-nums; margin-top: .2rem; }}
.split-pct {{ font-size: .76rem; color: {NOIR}; opacity: .7; }}

/* pipeline */
.flow {{ display: flex; align-items: center; flex-wrap: wrap; gap: .35rem; margin: .7rem 0 .4rem; }}
.flow-step {{ padding: .4rem .8rem; border-radius: 999px; background: {CREME}; font-size: .8rem; color: {NOIR}; font-weight: 500; }}
.flow-step b {{ font-weight: 700; }}
.flow-arrow {{ color: {NOIR}; opacity: .45; font-size: .8rem; }}

.ft {{ margin-top: 2.2rem; color: {NOIR}; opacity: .6; font-size: .78rem; display: flex; justify-content: space-between; flex-wrap: wrap; gap: .5rem; }}
.ft a {{ color: {NOIR}; }}

/* widgets dans les cartes */
div[class*="st-key-carte-"] label[data-testid="stWidgetLabel"] p {{ font-size: .76rem; font-weight: 600; color: {NOIR}; opacity: .75; }}
div[class*="st-key-carte-"] div[data-baseweb="select"] > div,
div[class*="st-key-carte-"] div[data-baseweb="input"] {{ background: {CREME}; border-radius: 14px; border: none; }}
</style>
"""
