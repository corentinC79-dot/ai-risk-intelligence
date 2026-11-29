"""
AI Risk Intelligence — point d'entrée de l'appli (Streamlit).

Ce fichier règle la page, applique le design (ui.py), construit le menu de
navigation et le panneau « analyse en cours ». Les pages elles-mêmes sont dans
vues.py, l'état partagé (analyse, notes) dans etat.py.

Lancer l'appli : .venv/bin/streamlit run app.py
"""

from html import escape
from pathlib import Path

import streamlit as st

import etat
import ui
import vues

ASSETS = Path(__file__).parent / "assets"

st.set_page_config(page_title="AI Risk Intelligence", page_icon=str(ASSETS / "icone.svg"), layout="wide")
ui.appliquer_style()
st.logo(str(ASSETS / "logo.svg"), size="large", icon_image=str(ASSETS / "icone.svg"))

# --- Pages, rangées par sections dans le menu de gauche ---------------------------------------------
pages = {
    "vue": st.Page(vues.page_vue_ensemble, title="Vue d'ensemble", icon=":material/dashboard:",
                   url_path="vue-ensemble", default=True),
    "registre": st.Page(vues.page_registre, title="Registre des risques", icon=":material/list_alt:",
                        url_path="registre"),
    "matrice": st.Page(vues.page_matrice, title="Matrice de criticité", icon=":material/grid_view:",
                       url_path="matrice"),
    "questions": st.Page(vues.page_questions, title="Questions au document", icon=":material/search:",
                         url_path="questions"),
    "veille": st.Page(vues.page_veille, title="Veille & signaux faibles", icon=":material/newspaper:",
                      url_path="veille"),
    "comparer": st.Page(vues.page_comparer, title="Comparaison", icon=":material/compare_arrows:",
                        url_path="comparaison"),
    "rapports": st.Page(vues.page_rapports, title="Rapports & exports", icon=":material/download:",
                        url_path="rapports"),
    "nouvelle": st.Page(vues.page_nouvelle_analyse, title="Nouvelle analyse", icon=":material/add_circle:",
                        url_path="nouvelle-analyse"),
    "methode": st.Page(vues.page_methode, title="Méthode & glossaire", icon=":material/menu_book:",
                       url_path="methode"),
}
vues.PAGES.update(pages)

navigation = st.navigation({
    "Analyse": [pages["vue"], pages["registre"], pages["matrice"]],
    "Approfondir": [pages["questions"], pages["veille"], pages["comparer"]],
    "Livrables": [pages["rapports"]],
    "Démarrer": [pages["nouvelle"], pages["methode"]],
})

# --- Panneau « analyse en cours » sous le menu ------------------------------------------------------
with st.sidebar:
    a = etat.analyse()
    ctx = a["contexte"]
    source = {"exemple": "Exemple", "pdf": "PDF importé"}.get(ctx.get("source"), "Sauvegarde")
    st.markdown(f'<div class="contexte"><div class="nom">{escape(ctx["entite"])}</div>'
                f'<div class="doc">{escape(ctx["document"])} · p. {escape(str(ctx["pages"]))}</div>'
                f'<span class="puce info">{source}</span> <span class="puce ok">{len(etat.retenus())} risques</span>'
                f'</div>', unsafe_allow_html=True)
    st.page_link(pages["nouvelle"], label="Analyser une autre entreprise", icon=":material/swap_horiz:")
    st.caption("Outil d'aide à l'analyse : les résultats doivent être validés par un professionnel. "
               "Données publiques uniquement · 100 % gratuit.")

navigation.run()
