"""
Système visuel de l'appli : styles (CSS) et petits composants réutilisables
(en-tête de page, cartes d'indicateurs, badges de criticité, matrice).

Avoir un seul fichier pour le design garantit un rendu cohérent sur toutes les pages.
"""

from html import escape

import streamlit as st

from criticite import NIVEAUX_CRITICITE, NOTES_POSSIBLES, matrice, niveau, score
from prompts import NIVEAUX

# --- Jetons de design (repris de Ceovo : fond crème, or comme couleur de marque) ---
OR = "#9a6a12"          # couleur de marque : liens, éléments actifs
OR_CLAIR = "#d4a64a"    # or clair (dégradés)
VIOLET = "#7c5cd6"      # 2e série de graphiques (comparaison)
GRIS = "#6f6a60"        # texte secondaire
BLEU, BLEU_CLAIR = OR, OR_CLAIR   # anciens noms, gardés pour compatibilité
COULEURS = {nom: couleur for _, nom, _, couleur in NIVEAUX_CRITICITE}
ORDRE_NIVEAUX = ["Critique", "Élevée", "Modérée", "Faible"]
LIBELLES = {"financier": "Financier", "operationnel": "Opérationnel", "reglementaire": "Réglementaire"}
ICONES_CAT = {"financier": "💶", "operationnel": "⚙️", "reglementaire": "⚖️"}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Geist:wght@400;500;600;700&family=Geist+Mono:wght@500&display=swap');

/* Toutes les couleurs au même endroit (comme dans Ceovo) */
:root {
  --bg:#f6f4ef; --surface:#ffffff; --surface-2:#f1ede4; --border:#e6e0d3;
  --text:#16130d; --muted:#6f6a60; --accent:#9a6a12; --accent-2:#d4a64a;
  --accent-soft:#f6ecd6; --glow:rgba(176,125,31,.18); --gain:#0f9d58; --loss:#e5484d;
}
html, body, .stApp, [class*="css"], .stMarkdown, button, input, textarea, select {
  font-family:'Geist', system-ui, -apple-system, sans-serif !important; }
.stApp {background:var(--bg);}
header[data-testid="stHeader"] {background:transparent;}
.block-container {padding-top:3.2rem; padding-bottom:3rem; max-width:1240px;}
h1, h2, h3, h4, h5 {color:var(--text); letter-spacing:-0.02em;}
* {scrollbar-width:thin; scrollbar-color:var(--border) transparent;}

/* Apparition douce des cartes (désactivée si « réduire les animations » est activé) */
@keyframes apparition {from {opacity:0; transform:translateY(12px);} to {opacity:1; transform:none;}}
.carte, .kpi, .entete, .citation {animation:apparition .5s cubic-bezier(.22,1,.36,1) both;}
.grille-kpi .kpi:nth-child(2){animation-delay:.05s} .grille-kpi .kpi:nth-child(3){animation-delay:.1s}
.grille-kpi .kpi:nth-child(4){animation-delay:.15s} .grille-kpi .kpi:nth-child(5){animation-delay:.2s}
@media (prefers-reduced-motion: reduce) {*, *::before, *::after {animation-duration:.01ms !important; transition-duration:.01ms !important;}}

/* En-tête de page */
.entete {display:flex; justify-content:space-between; align-items:flex-end; gap:1rem; flex-wrap:wrap; margin-bottom:1.8rem;}
.entete h1 {font-size:1.75rem; margin:0; padding:0; font-weight:600; letter-spacing:-0.03em;}
.entete p {margin:.3rem 0 0 0; color:var(--muted); font-size:.9rem;}
.puces {display:flex; gap:.4rem; flex-wrap:wrap;}

/* Petit titre de carte en capitales dorées */
.titre-carte {font-size:.72rem; font-weight:600; text-transform:uppercase; letter-spacing:.08em; color:var(--accent);
              margin:.4rem 0 .7rem 0;}

/* Puces et badges */
.puce {display:inline-block; padding:.14rem .62rem; border-radius:999px; font-size:.72rem; font-weight:500;
       background:var(--surface); color:var(--muted); border:1px solid var(--border); white-space:nowrap;}
.puce.info {background:var(--accent-soft); color:var(--accent); border-color:rgba(154,106,18,.3);}
.puce.ok {background:#e7f5ec; color:#0b7a43; border-color:#c9e8d5;}
.badge {display:inline-block; padding:.12rem .55rem; border-radius:8px; font-size:.75rem; font-weight:600;
        color:#1a1a1a; white-space:nowrap; font-variant-numeric:tabular-nums;}

/* Cartes (et conteneurs à bordure de Streamlit) */
.carte, .kpi, div[data-testid="stVerticalBlockBorderWrapper"], div[data-testid="stExpander"] details,
div[data-testid="stLayoutWrapper"] > div[data-testid="stVerticalBlock"] {
  background:var(--surface) !important; border:1px solid var(--border) !important; border-radius:16px !important;
  box-shadow:0 1px 2px rgba(0,0,0,.04); transition:border-color .3s ease;}
.carte:hover, .kpi:hover, div[data-testid="stVerticalBlockBorderWrapper"]:hover,
div[data-testid="stLayoutWrapper"] > div[data-testid="stVerticalBlock"]:hover {border-color:rgba(154,106,18,.3) !important;}
.carte {padding:1.1rem 1.2rem; height:100%;}
.carte h4 {margin:0 0 .35rem 0; font-size:.98rem; font-weight:600; color:var(--text);}
.carte p {margin:0; color:var(--muted); font-size:.88rem; line-height:1.5;}

/* Indicateurs */
.grille-kpi {display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:.8rem; margin-bottom:.6rem;}
.kpi {padding:.95rem 1.1rem;}
.kpi .libelle {display:flex; align-items:center; gap:.45rem; color:var(--muted); font-size:.72rem; font-weight:600;
               text-transform:uppercase; letter-spacing:.06em;}
.kpi .libelle::before {content:""; width:7px; height:7px; border-radius:999px; background:var(--accent-kpi, var(--accent));}
.kpi .valeur {font-size:1.85rem; font-weight:600; color:var(--text); line-height:1.15; margin-top:.35rem;
              letter-spacing:-0.03em; font-variant-numeric:tabular-nums;}
.kpi .detail {color:var(--muted); font-size:.76rem; margin-top:.15rem;}
@media (max-width:640px) {.grille-kpi {grid-template-columns:repeat(2, 1fr);} .kpi .valeur {font-size:1.45rem;}
  .block-container {padding-top:3.6rem;} .entete h1 {font-size:1.45rem;}}

/* Citation et fiche risque */
.citation {border-left:3px solid var(--accent-2); background:var(--accent-soft); padding:.8rem 1rem;
           border-radius:0 12px 12px 0; font-style:italic; color:#3a3224; margin:.6rem 0; line-height:1.55;}
.fiche-titre {font-size:1.1rem; font-weight:600; letter-spacing:-0.01em; color:var(--text); margin:.5rem 0; line-height:1.35;}
.ligne-risque {display:flex; align-items:center; gap:.7rem; padding:.55rem 0; border-bottom:1px solid var(--border);}
.ligne-risque:last-child {border-bottom:none;}
.ligne-risque .nom {flex:1; color:var(--text); font-size:.88rem;}
.ligne-risque .id {color:var(--muted); font-size:.75rem; font-weight:600; width:2.4rem; font-family:'Geist Mono', monospace;}

/* Barre latérale façon Ceovo */
section[data-testid="stSidebar"] {background:var(--bg) !important; border-right:1px solid var(--border);}
header[data-testid="stNavSectionHeader"] p {font-size:.68rem !important; font-weight:600 !important; text-transform:uppercase;
  letter-spacing:.08em; color:var(--accent) !important;}
a[data-testid="stSidebarNavLink"] {border-radius:12px; border:1px solid transparent; padding:.42rem .7rem; transition:all .2s ease;}
a[data-testid="stSidebarNavLink"] p {color:var(--muted); font-weight:500; font-size:.9rem;}
a[data-testid="stSidebarNavLink"] [data-testid="stIconMaterial"] {color:var(--muted) !important;}
a[data-testid="stSidebarNavLink"]:hover {background:transparent;}
a[data-testid="stSidebarNavLink"]:hover p {color:var(--text);}
a[data-testid="stSidebarNavLink"][aria-current="page"] {background:var(--surface); border-color:var(--border);
  box-shadow:0 1px 2px rgba(0,0,0,.05);}
a[data-testid="stSidebarNavLink"][aria-current="page"] p {color:var(--text); font-weight:600;}
a[data-testid="stSidebarNavLink"][aria-current="page"] [data-testid="stIconMaterial"] {color:var(--accent) !important;}
.contexte {background:var(--surface); border:1px solid var(--border); border-radius:14px; padding:.8rem .9rem; font-size:.82rem;}
.contexte .nom {font-weight:600; color:var(--text); font-size:.98rem; letter-spacing:-0.01em;}
.contexte .doc {color:var(--muted); margin:.15rem 0 .5rem 0;}

/* Boutons : principal en dégradé doré avec halo, secondaires sobres */
.stButton button, .stDownloadButton button {border-radius:12px; font-weight:600; border:1px solid var(--border);
  background:var(--surface); color:var(--text); transition:all .2s ease;}
.stButton button:hover, .stDownloadButton button:hover {border-color:rgba(154,106,18,.45); color:var(--accent);}
.stButton button[kind="primary"], .stDownloadButton button[kind="primary"] {
  background:linear-gradient(135deg, var(--accent-2), var(--accent)); color:#fff; border:none;
  box-shadow:0 6px 20px var(--glow);}
.stButton button[kind="primary"]:hover {filter:brightness(1.05); color:#fff;}

/* Champs, tableaux, onglets de sélection */
div[data-baseweb="input"], div[data-baseweb="select"] > div, div[data-testid="stFileUploaderDropzone"] {
  border-radius:12px !important; background:var(--surface) !important;}
div[data-testid="stDataFrame"], div[data-testid="stDataEditor"] {border:1px solid var(--border); border-radius:16px;
  overflow:hidden; background:var(--surface);}
.stAlert {border-radius:14px;}
.matrice, .matrice th, .matrice td, .matrice tr {border:none !important; background-clip:padding-box;}
.matrice th {background:transparent !important;}
/* Graphiques sur fond transparent (ils prennent la couleur blanche de leur carte) */
div[data-testid="stVegaLiteChart"] canvas, div[data-testid="stVegaLiteChart"] svg.marks {background:transparent !important;}
footer {visibility:hidden;}
</style>
"""


def appliquer_style():
    st.markdown(CSS, unsafe_allow_html=True)


def entete(titre, sous_titre="", puces=()):
    """Titre de page + sous-titre + puces de contexte à droite."""
    html_puces = "".join(f'<span class="puce {c}">{escape(t)}</span>' for t, c in puces)
    st.markdown(f'<div class="entete"><div><h1>{escape(titre)}</h1><p>{escape(sous_titre)}</p></div>'
                f'<div class="puces">{html_puces}</div></div>', unsafe_allow_html=True)


def titre_carte(texte):
    """Petit titre en capitales dorées, au-dessus d'une carte (comme dans Ceovo)."""
    st.markdown(f'<div class="titre-carte">{escape(texte)}</div>', unsafe_allow_html=True)


def kpi(colonne, libelle, valeur, detail="", accent=BLEU_CLAIR):
    colonne.markdown(f'<div class="kpi" style="--accent-kpi:{accent}"><div class="libelle">{escape(libelle)}</div>'
                     f'<div class="valeur">{escape(str(valeur))}</div><div class="detail">{escape(detail)}</div></div>',
                     unsafe_allow_html=True)


def rangee_kpi(indicateurs):
    """
    Plusieurs cartes d'indicateurs dans une grille qui s'adapte à l'écran :
    toutes sur une ligne sur ordinateur, deux par ligne sur téléphone.
    indicateurs = [(libellé, valeur, détail, couleur d'accent), …]
    """
    cartes = "".join(
        f'<div class="kpi" style="--accent-kpi:{accent}"><div class="libelle">{escape(libelle)}</div>'
        f'<div class="valeur">{escape(str(valeur))}</div><div class="detail">{escape(detail)}</div></div>'
        for libelle, valeur, detail, accent in indicateurs)
    st.markdown(f'<div class="grille-kpi">{cartes}</div>', unsafe_allow_html=True)


def badge(nom_niveau, score_criticite=None):
    texte = f"{score_criticite} · {nom_niveau}" if score_criticite is not None else nom_niveau
    return f'<span class="badge" style="background:{COULEURS[nom_niveau]}">{escape(texte)}</span>'


def carte(titre, texte):
    return f'<div class="carte"><h4>{titre}</h4><p>{texte}</p></div>'


def liste_risques(risques):
    """Liste compacte : numéro, nom, badge de criticité."""
    lignes = "".join(
        f'<div class="ligne-risque"><span class="id">{r["id"]}</span><span class="nom">{escape(r["titre"])}</span>'
        f'{badge(r["niveau"], r["score"])}</div>' for r in risques)
    st.markdown(f'<div class="carte">{lignes}</div>', unsafe_allow_html=True)


def matrice_html(risques_evalues, compacte=False):
    """Grille 4×4 : couleur de la case = niveau de criticité, numéros des risques dedans."""
    cases = matrice(risques_evalues)
    titres = {r["id"]: r["titre"].replace('"', "'") for r in risques_evalues}
    hauteur = 54 if compacte else 82
    style = (f"padding:6px;text-align:center;vertical-align:middle;color:#1a1a1a;height:{hauteur}px;"
             "border-radius:12px;font-size:.82em;")
    html = ['<table class="matrice" style="border-collapse:separate;border-spacing:6px;width:100%;margin:auto;'
            'table-layout:fixed;border:none">']
    for p in (4, 3, 2, 1):
        etiquette = f"P{p}" if compacte else f"P{p} · {NIVEAUX[p]}"
        html.append(f'<tr><th style="padding:4px;text-align:right;width:{11 if compacte else 15}%;white-space:nowrap;'
                    f'color:#6f6a60;font-size:.8em;font-weight:600">{etiquette}</th>')
        for i in NOTES_POSSIBLES:
            ids = cases[(p, i)]
            if compacte:
                # Version résumée : le nombre de risques, la liste apparaît au survol
                infobulle = escape(" · ".join(f"{x} {titres[x]}" for x in ids))
                contenu = (f'<span title="{infobulle}" style="display:inline-block;min-width:1.9em;padding:2px 8px;'
                           f'border-radius:999px;background:rgba(255,255,255,.85);font-weight:700;font-size:1.05em">'
                           f'{len(ids)}</span>') if ids else ""
            else:
                contenu = " ".join(
                    f'<span title="{escape(titres[x])}" style="display:inline-block;margin:2px;padding:0 6px;'
                    f'border-radius:8px;background:rgba(255,255,255,.82);font-weight:700">{x}</span>' for x in ids)
            html.append(f'<td style="{style}width:{22 if compacte else 21}%;background:{niveau(score(p, i))[2]}">'
                        f'{contenu}</td>')
        html.append("</tr>")
    html.append("<tr><th></th>" + "".join(
        f'<th style="padding:4px;text-align:center;color:#6f6a60;font-size:.8em;font-weight:600">'
        f'{"I" + str(i) if compacte else "I" + str(i) + " · " + NIVEAUX[i]}</th>' for i in NOTES_POSSIBLES)
        + "</tr></table>")
    st.markdown("".join(html), unsafe_allow_html=True)
