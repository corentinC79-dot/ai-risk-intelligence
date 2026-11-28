"""
AI Risk Intelligence — interface web (Streamlit).

V1 : importer un PDF, choisir les pages à analyser, puis faire identifier
les risques par Claude (chaque risque avec son extrait source et sa page).

Lancer l'appli : .venv/bin/streamlit run app.py
"""

import io

import pandas as pd
import streamlit as st

from analyse import ErreurAnalyse, analyser_risques
from verification import INTROUVABLE, PAGE_CORRIGEE, VERIFIE, verifier_extraits
from lecture_pdf import estimer_tokens, extraire_pages, resume_lecture, suggerer_plage

def nombre(n):
    """Écrit un nombre à la française : 4553810 -> "4 553 810"."""
    return f"{n:,}".replace(",", " ")


# Au-delà de cette taille, l'analyse devient lente et chère : on prévient.
LIMITE_TOKENS_CONSEILLEE = 300_000


# --- Mise en page générale --------------------------------------------------
st.set_page_config(page_title="AI Risk Intelligence", page_icon="🛡️", layout="wide")

st.title("🛡️ AI Risk Intelligence")
st.caption("Identification des risques financiers, opérationnels et réglementaires "
           "à partir de rapports annuels publics.")

# Rappel permanent : l'outil assiste, un professionnel valide.
st.warning(
    "**Outil d'aide à l'analyse.** Les résultats sont produits par une IA et doivent "
    "être **vérifiés et validés par un professionnel** du risque avant toute utilisation.",
    icon="⚠️",
)


# --- Lecture du PDF (mise en cache) ------------------------------------------
# Lire un gros rapport prend ~20 secondes. Le "cache" garde le résultat en
# mémoire : si on change un réglage, on ne relit pas tout le PDF.
@st.cache_data(show_spinner=False)
def lire_pdf(contenu_pdf: bytes):
    return extraire_pages(io.BytesIO(contenu_pdf))


# --- 1. Import du document ---------------------------------------------------
st.header("1. Importer un rapport")
fichier = st.file_uploader(
    "Rapport annuel ou document d'enregistrement universel (PDF, données publiques uniquement)",
    type="pdf",
)

if fichier is None:
    st.info("Importe un PDF pour commencer.")
    st.stop()  # rien d'autre à afficher tant qu'il n'y a pas de fichier

try:
    with st.spinner("Lecture du PDF en cours… (jusqu'à 30 secondes pour un gros rapport)"):
        pages = lire_pdf(fichier.getvalue())
except Exception as erreur:
    st.error(f"Impossible de lire ce PDF : {erreur}")
    st.stop()

resume = resume_lecture(pages)

col1, col2, col3 = st.columns(3)
col1.metric("Pages", resume["nb_pages"])
col2.metric("Caractères", nombre(resume["nb_caracteres"]))
col3.metric("Pages sans texte", resume["nb_pages_vides"])

if resume["nb_pages_vides"]:
    st.caption(f"Pages sans texte (souvent des images scannées, non analysables) : "
               f"{resume['pages_vides'][:30]}")


# --- 2. Choix des pages à analyser -------------------------------------------
st.header("2. Choisir les pages à analyser")
st.write("Un rapport complet est trop volumineux pour être analysé d'un coup. "
         "On cible en priorité le chapitre **« Facteurs de risque »**.")

suggestion = suggerer_plage(pages)
if suggestion:
    st.success(f"Chapitre « Facteurs de risque » détecté automatiquement : "
               f"pages {suggestion[0]} à {suggestion[1]}. Tu peux ajuster ci-dessous.")
    debut_defaut, fin_defaut = suggestion
else:
    st.info("Chapitre « Facteurs de risque » non détecté : choisis les pages manuellement.")
    debut_defaut, fin_defaut = 1, min(resume["nb_pages"], 30)

col_debut, col_fin = st.columns(2)
debut = col_debut.number_input("Première page", 1, resume["nb_pages"], debut_defaut)
fin = col_fin.number_input("Dernière page", 1, resume["nb_pages"], fin_defaut)

if debut > fin:
    st.error("La première page doit être avant la dernière page.")
    st.stop()

selection = [p for p in pages if debut <= p["page"] <= fin]
texte_selection = "\n".join(p["texte"] for p in selection)
tokens = estimer_tokens(texte_selection)

st.write(f"**Sélection : {len(selection)} pages, environ {nombre(tokens)} tokens.**")
if tokens > LIMITE_TOKENS_CONSEILLEE:
    st.warning(f"Sélection volumineuse (plus de {nombre(LIMITE_TOKENS_CONSEILLEE)} tokens) : "
               "l'analyse sera plus longue et plus chère. Réduis la plage si possible.")

with st.expander("Aperçu du texte extrait (première page de la sélection)"):
    if selection:
        st.text(selection[0]["texte"][:2000] or "(page sans texte)")


# --- 3. Analyse des risques par Claude -------------------------------------
st.header("3. Analyser les risques")

# Les résultats sont gardés en mémoire ("session_state") pour ne pas relancer
# une analyse payante à chaque clic sur la page. Ils sont liés au fichier et
# à la plage de pages : si l'un des deux change, il faut relancer l'analyse.
cle_analyse = (fichier.name, fichier.size, debut, fin)

if st.button("Lancer l'analyse", type="primary",
             help="Envoie les pages choisies à Claude. Durée : 1 à 5 minutes."):
    with st.spinner("Analyse en cours par Claude… (1 à 5 minutes, ne ferme pas la page)"):
        try:
            risques, infos = analyser_risques(selection)
            # Étape 4 : chaque extrait est recherché dans le texte du PDF.
            risques = verifier_extraits(risques, selection)
            st.session_state["analyse"] = {"cle": cle_analyse, "risques": risques, "infos": infos}
        except ErreurAnalyse as erreur:
            st.error(str(erreur))
            st.stop()

analyse = st.session_state.get("analyse")
if not analyse or analyse["cle"] != cle_analyse:
    st.info("Clique sur « Lancer l'analyse » pour identifier les risques de la sélection.")
    st.stop()

risques, infos = analyse["risques"], analyse["infos"]
st.caption(f"Modèle : {infos['modele']} · {nombre(infos['tokens_entree'])} tokens lus · "
           f"{nombre(infos['tokens_sortie'])} tokens écrits · "
           f"coût estimé : {infos['cout_estime_dollars']} $")

# Règle du cahier des charges : pas d'extrait vérifié = pas de risque affiché.
retenus = [r for r in risques if r["verification"] != INTROUVABLE]
ecartes = [r for r in risques if r["verification"] == INTROUVABLE]

BADGES = {VERIFIE: "✅ Vérifié", PAGE_CORRIGEE: "🔁 Page corrigée", INTROUVABLE: "❌ Introuvable"}

nb_corrigees = sum(r["verification"] == PAGE_CORRIGEE for r in risques)
message = (f"Vérification des extraits : {len(retenus)}/{len(risques)} retrouvés dans le PDF"
           + (f" (dont {nb_corrigees} avec page corrigée)" if nb_corrigees else "") + ".")
if ecartes:
    st.warning(message + f" {len(ecartes)} risque(s) écarté(s) faute d'extrait vérifiable (voir en bas).")
else:
    st.success(message)

# Petits compteurs par catégorie (risques retenus uniquement)
libelles = {"financier": "Financiers", "operationnel": "Opérationnels", "reglementaire": "Réglementaires"}
colonnes = st.columns(4)
colonnes[0].metric("Risques retenus", len(retenus))
for colonne, (code, libelle) in zip(colonnes[1:], libelles.items()):
    colonne.metric(libelle, sum(r["categorie"] == code for r in retenus))

# Filtre par catégorie
choix = st.multiselect("Filtrer par catégorie", list(libelles), default=list(libelles),
                       format_func=libelles.get)
affiches = [r for r in retenus if r["categorie"] in choix]

# Tableau récapitulatif
tableau = pd.DataFrame([{
    "Risque": r["titre"],
    "Catégorie": libelles[r["categorie"]],
    "Page": r["page"],
    "Extrait": BADGES[r["verification"]],
    "Référentiels": ", ".join(r["referentiels"]) or "—",
    "Description": r["description"],
} for r in affiches])
st.dataframe(tableau, hide_index=True, width="stretch")

# Détail de chaque risque avec son extrait source
st.subheader("Justification de chaque risque")
for r in affiches:
    with st.expander(f"{BADGES[r['verification']].split()[0]} {r['titre']} — "
                     f"{libelles[r['categorie']]} (page {r['page']})"):
        st.write(r["description"])
        st.markdown(f"> « {r['extrait']} »")
        source = f"Source : page {r['page']}"
        if r["verification"] == PAGE_CORRIGEE:
            source += f" (Claude avait indiqué la page {r['page_citee']})"
        st.caption(f"{BADGES[r['verification']]} · {source} · "
                   f"Référentiels : {', '.join(r['referentiels']) or 'aucun'}")

# Transparence : on montre ce qui a été écarté, et pourquoi.
if ecartes:
    with st.expander(f"❌ Risques écartés : extrait introuvable dans le PDF ({len(ecartes)})"):
        st.caption("Ces risques ont été proposés par Claude, mais leur extrait n'a pas été "
                   "retrouvé mot pour mot dans les pages analysées. Ils ne sont pas retenus.")
        for r in ecartes:
            st.markdown(f"**{r['titre']}** (page citée : {r['page_citee']})  \n> « {r['extrait']} »")
