"""
Système visuel de l'appli : styles (CSS) et petits composants réutilisables
(en-tête de page, cartes d'indicateurs, badges de criticité, matrice).

Avoir un seul fichier pour le design garantit un rendu cohérent sur toutes les pages.
"""

from html import escape

import streamlit as st

from criticite import NIVEAUX_CRITICITE, NOTES_POSSIBLES, matrice, niveau, score
from prompts import NIVEAUX

BLEU = "#1f3a5f"
BLEU_CLAIR = "#3f7cb0"
COULEURS = {nom: couleur for _, nom, _, couleur in NIVEAUX_CRITICITE}
ORDRE_NIVEAUX = ["Critique", "Élevée", "Modérée", "Faible"]
LIBELLES = {"financier": "Financier", "operationnel": "Opérationnel", "reglementaire": "Réglementaire"}
ICONES_CAT = {"financier": "💶", "operationnel": "⚙️", "reglementaire": "⚖️"}

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, button, input, textarea, select {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important; }
.block-container {padding-top: 3.2rem; padding-bottom: 3rem; max-width: 1280px;}
@media (max-width: 640px) {.block-container {padding-top: 3.6rem;} .entete h1 {font-size:1.45rem;}}
h1, h2, h3 {letter-spacing: -0.01em; color: #1a2433;}

/* En-tête de page */
.entete {display:flex; justify-content:space-between; align-items:flex-end; gap:1rem; flex-wrap:wrap;
         border-bottom:1px solid #e1e7ef; padding-bottom:.9rem; margin-bottom:1.3rem;}
.entete h1 {font-size:1.75rem; margin:0; padding:0; font-weight:700;}
.entete p {margin:.25rem 0 0 0; color:#5b6b80; font-size:.95rem;}
.puces {display:flex; gap:.4rem; flex-wrap:wrap;}

/* Puces et badges */
.puce {display:inline-block; padding:.18rem .6rem; border-radius:999px; font-size:.78rem; font-weight:600;
       background:#eef2f7; color:#33445a; border:1px solid #dde4ee; white-space:nowrap;}
.puce.ok {background:#e8f5e9; color:#22682a; border-color:#cfe8d1;}
.puce.info {background:#e8f0fa; color:#1f3a5f; border-color:#d3e1f2;}
.badge {display:inline-block; padding:.15rem .55rem; border-radius:6px; font-size:.78rem; font-weight:700;
        color:#1a1a1a; white-space:nowrap;}

/* Cartes */
.carte {background:#fff; border:1px solid #e1e7ef; border-radius:14px; padding:1.05rem 1.15rem;
        box-shadow:0 1px 2px rgba(16,30,54,.04); height:100%;}
.carte h4 {margin:0 0 .35rem 0; font-size:1rem; color:#1f3a5f;}
.carte p {margin:0; color:#5b6b80; font-size:.9rem; line-height:1.45;}
.kpi {background:#fff; border:1px solid #e1e7ef; border-radius:14px; padding:.85rem 1rem;
      box-shadow:0 1px 2px rgba(16,30,54,.04); border-top:4px solid var(--accent, #3f7cb0);}
.grille-kpi {display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:.75rem; margin-bottom:.4rem;}
@media (max-width: 640px) {.grille-kpi {grid-template-columns:repeat(2, 1fr);} .kpi .valeur {font-size:1.4rem;}}
.kpi .libelle {color:#5b6b80; font-size:.8rem; font-weight:600; text-transform:uppercase; letter-spacing:.03em;}
.kpi .valeur {font-size:1.75rem; font-weight:700; color:#1a2433; line-height:1.2; margin-top:.15rem;}
.kpi .detail {color:#7a889a; font-size:.78rem; margin-top:.1rem;}

/* Citation et fiche risque */
.citation {border-left:4px solid #3f7cb0; background:#f3f7fc; padding:.75rem 1rem; border-radius:0 10px 10px 0;
           font-style:italic; color:#2c3a4d; margin:.6rem 0; line-height:1.5;}
.fiche-titre {font-size:1.15rem; font-weight:700; color:#1a2433; margin:.2rem 0 .5rem 0; line-height:1.35;}
.ligne-risque {display:flex; align-items:center; gap:.6rem; padding:.5rem 0; border-bottom:1px solid #eef2f6;}
.ligne-risque:last-child {border-bottom:none;}
.ligne-risque .nom {flex:1; color:#1a2433; font-size:.9rem;}
.ligne-risque .id {color:#7a889a; font-size:.8rem; font-weight:600; width:2.4rem;}

/* Barre latérale */
section[data-testid="stSidebar"] {background:#ffffff; border-right:1px solid #e1e7ef;}
.contexte {background:#f6f8fb; border:1px solid #e1e7ef; border-radius:12px; padding:.75rem .85rem; font-size:.84rem;}
.contexte .nom {font-weight:700; color:#1f3a5f; font-size:.98rem;}
.contexte .doc {color:#5b6b80; margin:.15rem 0 .45rem 0;}

/* Divers */
div[data-testid="stExpander"] details {border-radius:12px; border-color:#e1e7ef; background:#fff;}
.stButton button, .stDownloadButton button {border-radius:10px; font-weight:600;}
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


def kpi(colonne, libelle, valeur, detail="", accent=BLEU_CLAIR):
    colonne.markdown(f'<div class="kpi" style="--accent:{accent}"><div class="libelle">{escape(libelle)}</div>'
                     f'<div class="valeur">{escape(str(valeur))}</div><div class="detail">{escape(detail)}</div></div>',
                     unsafe_allow_html=True)


def rangee_kpi(indicateurs):
    """
    Plusieurs cartes d'indicateurs dans une grille qui s'adapte à l'écran :
    toutes sur une ligne sur ordinateur, deux par ligne sur téléphone.
    indicateurs = [(libellé, valeur, détail, couleur d'accent), …]
    """
    cartes = "".join(
        f'<div class="kpi" style="--accent:{accent}"><div class="libelle">{escape(libelle)}</div>'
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
             "border-radius:10px;font-size:.82em;")
    html = ['<table style="border-collapse:separate;border-spacing:5px;width:100%;margin:auto;table-layout:fixed">']
    for p in (4, 3, 2, 1):
        etiquette = f"P{p}" if compacte else f"P{p} · {NIVEAUX[p]}"
        html.append(f'<tr><th style="padding:4px;text-align:right;width:{11 if compacte else 15}%;white-space:nowrap;'
                    f'color:#5b6b80;font-size:.8em;font-weight:600">{etiquette}</th>')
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
        f'<th style="padding:4px;text-align:center;color:#5b6b80;font-size:.8em;font-weight:600">'
        f'{"I" + str(i) if compacte else "I" + str(i) + " · " + NIVEAUX[i]}</th>' for i in NOTES_POSSIBLES)
        + "</tr></table>")
    st.markdown("".join(html), unsafe_allow_html=True)
