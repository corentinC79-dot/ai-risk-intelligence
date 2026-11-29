"""
État de l'appli : l'analyse en cours et les notes de l'analyste, partagées par
toutes les pages (Streamlit les garde dans `st.session_state` pendant la visite).

Au premier affichage, l'exemple AXA est chargé : le visiteur voit tout de suite
un résultat, sans rien télécharger.
"""

import json
from pathlib import Path

import streamlit as st

from criticite import evaluer, numeroter
from verification import INTROUVABLE

DOSSIER = Path(__file__).parent
EXEMPLES = {
    "AXA": {"fichier": DOSSIER / "exemples" / "axa_2025.json", "secteur": "Assurance",
            "description": "Assureur · URD 2025 · référentiel Solvabilité II"},
    "Société Générale": {"fichier": DOSSIER / "exemples" / "societe_generale_2025.json", "secteur": "Banque",
                         "description": "Banque · URD 2025 · référentiel Bâle III"},
}


@st.cache_data(show_spinner=False)
def lire_exemple(chemin: str):
    return json.loads(Path(chemin).read_text(encoding="utf-8"))


def installer(analyse, notes=None):
    """Remplace l'analyse en cours ; efface ce qui dépendait de l'ancienne."""
    st.session_state["analyse"] = analyse
    st.session_state["notes"] = dict(notes or {})
    st.session_state["version_notes"] = st.session_state.get("version_notes", 0) + 1
    for cle in ("rapport", "veille", "risque_choisi"):
        st.session_state.pop(cle, None)


def ouvrir_exemple(nom):
    exemple = lire_exemple(str(EXEMPLES[nom]["fichier"]))
    installer(dict(exemple, cle=f"exemple-{nom}", pages=None))


def analyse():
    """L'analyse en cours (l'exemple AXA par défaut)."""
    if "analyse" not in st.session_state:
        ouvrir_exemple("AXA")
    return st.session_state["analyse"]


def retenus():
    return numeroter([r for r in analyse()["risques"] if r["verification"] != INTROUVABLE])


def ecartes():
    return [r for r in analyse()["risques"] if r["verification"] == INTROUVABLE]


def notes():
    """Notes corrigées par l'analyste : {"R3": (probabilité, impact), …}."""
    return st.session_state.setdefault("notes", {})


def enregistrer_notes(nouvelles):
    st.session_state["notes"] = dict(nouvelles)


def evalues():
    """Risques retenus avec leurs notes finales (proposées ou corrigées) et leur criticité."""
    corrigees = notes()
    resultat = []
    for r in retenus():
        p, i = corrigees.get(r["id"], (r["probabilite"], r["impact"]))
        resultat.append(evaluer(dict(r, probabilite=p, impact=i, probabilite_ia=r["probabilite"],
                                     impact_ia=r["impact"], ajuste=(p, i) != (r["probabilite"], r["impact"]))))
    return resultat


def evaluer_exemple(nom):
    """Risques d'un exemple avec leurs notes proposées (pour la comparaison)."""
    ex = lire_exemple(str(EXEMPLES[nom]["fichier"]))
    return [evaluer(dict(r, probabilite_ia=r["probabilite"], impact_ia=r["impact"], ajuste=False))
            for r in numeroter([r for r in ex["risques"] if r["verification"] != INTROUVABLE])]
