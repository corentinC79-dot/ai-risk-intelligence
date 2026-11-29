"""
AI Risk Intelligence — interface web (Streamlit).

V1 : importer un PDF, choisir les pages à analyser, puis faire identifier
les risques par Claude (chaque risque avec son extrait source et sa page).
V2 : matrice de criticité probabilité × impact (notes proposées par l'IA,
corrigeables par l'analyste).
V3 : rapport Risk Management exportable en PDF, avec synthèse rédigée par l'IA.

Lancer l'appli : .venv/bin/streamlit run app.py
"""

import io
import re
import unicodedata
from datetime import date

import pandas as pd
import streamlit as st

from analyse import ErreurAnalyse, analyser_risques
from criticite import NOTES_POSSIBLES, classement, evaluer, matrice, niveau, numeroter, score
from verification import INTROUVABLE, PAGE_CORRIGEE, VERIFIE, verifier_extraits
from lecture_pdf import estimer_tokens, extraire_pages, resume_lecture, suggerer_plage
from prompts import ECHELLE_IMPACT, ECHELLE_PROBABILITE, NIVEAUX
from rapport_pdf import generer_rapport_pdf
from synthese import rediger_synthese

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
# Chaque risque retenu reçoit un numéro court (R1, R2…) pour la matrice.
retenus = numeroter([r for r in risques if r["verification"] != INTROUVABLE])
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
    "N°": r["id"],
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
    with st.expander(f"{BADGES[r['verification']].split()[0]} {r['id']} · {r['titre']} — "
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


# --- 4. Matrice de criticité (V2) --------------------------------------------
st.header("4. Matrice de criticité")
st.write("Les notes de **probabilité** et d'**impact** (de 1 à 4) sont **proposées par l'IA** "
         "à partir du document. **Corrige-les** dans le tableau si ton analyse diffère : "
         "la matrice et le classement se mettent à jour.")

with st.expander("Échelles de notation utilisées"):
    st.table(pd.DataFrame([{
        "Niveau": f"{n} — {NIVEAUX[n]}",
        "Probabilité (horizon 1-3 ans)": ECHELLE_PROBABILITE[n],
        "Impact": ECHELLE_IMPACT[n],
    } for n in NOTES_POSSIBLES]).set_index("Niveau"))
    st.caption("Criticité = probabilité × impact : 🟩 1-3 faible · 🟨 4-6 modérée · "
               "🟧 8-9 élevée · 🟥 12-16 critique.")

# Tableau éditable des notes. Le "numéro de version" permet de revenir aux
# notes de l'IA : changer la clé du tableau efface les corrections.
version = st.session_state.setdefault("version_notes", 0)
notes_ia = pd.DataFrame([{
    "N°": r["id"],
    "Risque": r["titre"],
    "Probabilité": r["probabilite"],
    "Impact": r["impact"],
    "Justification de l'IA": r["justification_notation"],
} for r in retenus])

notes = st.data_editor(
    notes_ia,
    key=f"notes_{abs(hash(cle_analyse))}_{version}",
    hide_index=True,
    width="stretch",
    disabled=["N°", "Risque", "Justification de l'IA"],
    column_config={
        "Probabilité": st.column_config.SelectboxColumn(
            options=list(NOTES_POSSIBLES), required=True, width="small",
            help="1 peu probable · 2 possible · 3 probable · 4 quasi certain"),
        "Impact": st.column_config.SelectboxColumn(
            options=list(NOTES_POSSIBLES), required=True, width="small",
            help="1 limité · 2 notable · 3 significatif · 4 menace majeure"),
        "Justification de l'IA": st.column_config.TextColumn(width="large"),
    },
)
if st.button("↩️ Revenir aux notes proposées par l'IA"):
    st.session_state["version_notes"] = version + 1
    st.rerun()

# Notes finales = notes du tableau (éventuellement corrigées) ; on garde la
# trace de la proposition de l'IA pour savoir qui a noté quoi.
evalues = []
for r, (_, ligne) in zip(retenus, notes.iterrows()):
    p = int(ligne["Probabilité"]) if pd.notna(ligne["Probabilité"]) else r["probabilite"]
    i = int(ligne["Impact"]) if pd.notna(ligne["Impact"]) else r["impact"]
    ajuste = (p, i) != (r["probabilite"], r["impact"])
    evalues.append(evaluer(dict(r, probabilite=p, impact=i,
                                probabilite_ia=r["probabilite"], impact_ia=r["impact"],
                                ajuste=ajuste)))

PASTILLES = {"Critique": "🟥", "Élevée": "🟧", "Modérée": "🟨", "Faible": "🟩"}
colonnes = st.columns(5)
colonnes[0].metric("Notes ajustées", f"{sum(r['ajuste'] for r in evalues)}/{len(evalues)}")
for colonne, (nom, pastille) in zip(colonnes[1:], PASTILLES.items()):
    colonne.metric(f"{pastille} {nom}", sum(r["niveau"] == nom for r in evalues))


def matrice_html(risques_evalues):
    """Dessine la grille 4×4 en HTML : couleur de la case = niveau de criticité."""
    cases = matrice(risques_evalues)
    titres = {r["id"]: r["titre"].replace('"', "'") for r in risques_evalues}
    style_case = ("padding:8px;border:2px solid white;text-align:center;vertical-align:middle;"
                  "color:#1a1a1a;width:21%;height:72px;font-size:0.9em;")
    html = ['<table style="border-collapse:collapse;width:100%;max-width:820px;margin:auto">']
    for p in (4, 3, 2, 1):  # la probabilité la plus forte en haut
        html.append("<tr>")
        html.append(f'<th style="padding:6px;text-align:right;font-weight:600;width:16%">'
                    f"P{p} — {NIVEAUX[p]}</th>")
        for i in NOTES_POSSIBLES:
            couleur = niveau(score(p, i))[2]
            contenu = " ".join(
                f'<span title="{titres[x]}" style="display:inline-block;margin:2px;padding:1px 6px;'
                f'border-radius:8px;background:rgba(255,255,255,0.75);font-weight:600">{x}</span>'
                for x in cases[(p, i)])
            html.append(f'<td style="{style_case}background:{couleur}">{contenu}</td>')
        html.append("</tr>")
    html.append("<tr><th></th>" + "".join(
        f'<th style="padding:6px;text-align:center;font-weight:600">I{i} — {NIVEAUX[i]}</th>'
        for i in NOTES_POSSIBLES) + "</tr>")
    html.append("</table>")
    return "".join(html)


st.subheader("Matrice probabilité × impact")
st.caption("Lignes : probabilité (P, de bas en haut) · Colonnes : impact (I, de gauche à droite). "
           "Survole un numéro pour voir le nom du risque.")
st.markdown(matrice_html(evalues), unsafe_allow_html=True)

st.subheader("Classement des risques par criticité")
st.dataframe(pd.DataFrame([{
    "Rang": rang,
    "N°": r["id"],
    "Risque": r["titre"],
    "Criticité": f"{r['pastille']} {r['score']} — {r['niveau']}",
    "P × I": f"{r['probabilite']} × {r['impact']}",
    "Notes": (f"👤 Ajustées (IA : {r['probabilite_ia']} × {r['impact_ia']})"
              if r["ajuste"] else "🤖 IA"),
    "Catégorie": libelles[r["categorie"]],
} for rang, r in enumerate(classement(evalues), start=1)]), hide_index=True, width="stretch")
st.caption("À score égal, le risque dont l'impact est le plus fort est classé devant.")


# --- 5. Rapport PDF (V3) -------------------------------------------------------
st.header("5. Rapport Risk Management (PDF)")
st.write("Le rapport reprend **l'état actuel de la page**, y compris tes corrections de notes. "
         "Fais tes ajustements dans la section 4 **avant** de générer le rapport.")

col_entite, col_analyste = st.columns(2)
entite = col_entite.text_input("Entité analysée", placeholder="ex. AXA, Société Générale…")
analyste = col_analyste.text_input("Analyste (facultatif)", placeholder="ton nom")

# "Empreinte" de ce que le rapport doit refléter : si les notes ou le nom de
# l'entité changent, la synthèse déjà rédigée n'est plus à jour.
empreinte = (cle_analyse, entite.strip(),
             tuple((r["id"], r["probabilite"], r["impact"]) for r in evalues))

if st.button("📝 Générer le rapport", type="primary", disabled=not entite.strip(),
             help="Rédaction de la synthèse par Claude (≈ 20 secondes, quelques centimes), "
                  "puis mise en page du PDF."):
    contexte = {
        "entite": entite.strip(),
        "analyste": analyste.strip(),
        "document": fichier.name,
        "pages": f"{debut} à {fin}",
        "modele": infos["modele"],
        "date": date.today().strftime("%d/%m/%Y"),
    }
    with st.spinner("Rédaction de la synthèse par Claude, puis mise en page du PDF…"):
        try:
            synthese, infos_synthese = rediger_synthese(evalues, contexte)
            pdf = generer_rapport_pdf(evalues, ecartes, synthese, contexte)
            st.session_state["rapport"] = {"empreinte": empreinte, "pdf": pdf,
                                           "infos": infos_synthese, "synthese": synthese}
        except ErreurAnalyse as erreur:
            st.error(str(erreur))

if not entite.strip():
    st.caption("Indique le nom de l'entité pour pouvoir générer le rapport.")

rapport = st.session_state.get("rapport")
if rapport and rapport["empreinte"][0] == cle_analyse:
    if rapport["empreinte"] != empreinte:
        st.warning("Les notes ou le nom de l'entité ont changé depuis la génération : "
                   "clique à nouveau sur « Générer le rapport » pour le mettre à jour.")
    else:
        st.success(f"Rapport prêt. Synthèse : {nombre(rapport['infos']['tokens_entree'])} tokens lus, "
                   f"{nombre(rapport['infos']['tokens_sortie'])} écrits, coût estimé "
                   f"{rapport['infos']['cout_estime_dollars']} $.")
        if rapport["synthese"]["ids_inconnus"]:
            st.caption(f"Numéros cités par l'IA mais inexistants, retirés de la synthèse : "
                       f"{', '.join(rapport['synthese']['ids_inconnus'])}")
    # Nom de fichier sans accents ni espaces : "rapport_risques_societe_generale_2026-11-29.pdf"
    nom = unicodedata.normalize("NFKD", rapport["empreinte"][1]).encode("ascii", "ignore").decode()
    nom = re.sub(r"[^a-z0-9]+", "_", nom.lower()).strip("_") or "entite"
    st.download_button("⬇️ Télécharger le rapport PDF", data=rapport["pdf"],
                       file_name=f"rapport_risques_{nom}_{date.today().isoformat()}.pdf",
                       mime="application/pdf")
