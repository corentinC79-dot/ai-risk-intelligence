"""
AI Risk Intelligence — interface web (Streamlit), version 100 % gratuite.

Analyse des risques d'une entreprise à partir de son document d'enregistrement
universel (PDF public) : identification sourcée, vérification des extraits,
matrice de criticité, tableau de bord, questions au document, signaux faibles
dans l'actualité, comparaison, rapport PDF et export Excel.

Moteur par défaut : règles (gratuit, sans IA). L'IA Claude reste disponible en
option, uniquement si une clé API est configurée (payant).

Lancer l'appli : .venv/bin/streamlit run app.py
"""

import io
import json
import os
import re
import unicodedata
from datetime import date
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from criticite import NIVEAUX_CRITICITE, NOTES_POSSIBLES, classement, evaluer, matrice, niveau, numeroter, score
from exports import ouvrir, registre_excel, sauvegarder
from glossaire import NOTIONS, REFERENTIELS
from lecture_pdf import estimer_tokens, extraire_pages, resume_lecture, suggerer_plage
from moteur_regles import MOTEUR, analyser_risques_gratuit
from prompts import ECHELLE_IMPACT, ECHELLE_PROBABILITE, NIVEAUX
from rapport_pdf import generer_rapport_pdf
from recherche import Index, decouper_passages, surligner
from signaux import analyser_signaux, recuperer_actualites
from synthese_regles import rediger_synthese_gratuite
from verification import INTROUVABLE, PAGE_CORRIGEE, verifier_extraits

DOSSIER = Path(__file__).parent
EXEMPLES = {"AXA — URD 2025 (assureur)": DOSSIER / "exemples" / "axa_2025.json",
            "Société Générale — URD 2025 (banque)": DOSSIER / "exemples" / "societe_generale_2025.json"}
LIBELLES = {"financier": "Financier", "operationnel": "Opérationnel", "reglementaire": "Réglementaire"}
COULEURS = {nom: couleur for _, nom, _, couleur in NIVEAUX_CRITICITE}
PASTILLES = {nom: pastille for _, nom, pastille, _ in NIVEAUX_CRITICITE}
ORDRE_NIVEAUX = ["Critique", "Élevée", "Modérée", "Faible"]


def nombre(n):
    """Écrit un nombre à la française : 4553810 -> "4 553 810"."""
    return f"{n:,}".replace(",", " ")


def nom_fichier(texte):
    """« Société Générale » -> « societe_generale » (pour les noms de fichiers)."""
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", texte.lower()).strip("_") or "entite"


def cle_ia_disponible():
    """L'option payante n'apparaît que si une clé API Claude est configurée."""
    try:
        import analyse  # charge le fichier .env s'il existe
        return bool(os.environ.get("ANTHROPIC_API_KEY") or st.secrets.get("ANTHROPIC_API_KEY", ""))
    except Exception:
        return bool(os.environ.get("ANTHROPIC_API_KEY"))


# --- Mise en page générale ------------------------------------------------------------
st.set_page_config(page_title="AI Risk Intelligence", page_icon="🛡️", layout="wide")
st.markdown("""
<style>
.bandeau {background: linear-gradient(120deg, #1f3a5f 0%, #2f5d8a 60%, #3f7cb0 100%);
          color: white; padding: 1.4rem 1.8rem; border-radius: 14px; margin-bottom: 1rem;}
.bandeau h1 {color: white; margin: 0; font-size: 2.1rem;}
.bandeau p {color: #dce7f3; margin: .3rem 0 0 0; font-size: 1.02rem;}
.carte {background: white; border: 1px solid #dfe6ee; border-radius: 12px; padding: 1rem 1.1rem;
        height: 100%; box-shadow: 0 1px 3px rgba(20,40,70,.06);}
.carte h4 {margin: 0 0 .35rem 0; color: #1f3a5f;}
.carte p {margin: 0; color: #4a5a6e; font-size: .92rem;}
.etape {font-size: 1.6rem; font-weight: 700; color: #3f7cb0;}
div[data-testid="stMetric"] {background: white; border: 1px solid #dfe6ee; border-radius: 12px;
        padding: .6rem .9rem; box-shadow: 0 1px 3px rgba(20,40,70,.05);}
</style>""", unsafe_allow_html=True)

st.markdown('<div class="bandeau"><h1>🛡️ AI Risk Intelligence</h1>'
            '<p>Cartographie des risques financiers, opérationnels et réglementaires à partir des '
            'rapports annuels publics — 100 % gratuit, chaque risque justifié par un extrait vérifié.</p>'
            '</div>', unsafe_allow_html=True)


# --- Chargement des données (mis en cache) --------------------------------------------
@st.cache_data(show_spinner=False)
def lire_pdf(contenu_pdf: bytes):
    return extraire_pages(io.BytesIO(contenu_pdf))


@st.cache_data(show_spinner=False)
def charger_exemple(chemin: str):
    return json.loads(Path(chemin).read_text(encoding="utf-8"))


@st.cache_data(show_spinner=False, ttl=3600)
def actualites(requete: str):
    return recuperer_actualites(requete)


def installer_analyse(analyse, notes=None):
    """Remplace l'analyse en cours (et remet à zéro les rapports générés)."""
    st.session_state["analyse"] = analyse
    st.session_state["notes_chargees"] = notes or {}
    st.session_state.pop("rapport", None)


# --- Menu de gauche : choisir ce qu'on analyse -------------------------------------------
with st.sidebar:
    st.markdown("### 📂 Source")
    source = st.radio("Que veux-tu analyser ?",
                      ["📚 Exemple prêt à l'emploi", "📄 Importer un rapport PDF", "💾 Rouvrir une sauvegarde"],
                      label_visibility="collapsed")

    if source == "📚 Exemple prêt à l'emploi":
        choix = st.selectbox("Exemple", list(EXEMPLES))
        exemple = charger_exemple(str(EXEMPLES[choix]))
        cle = f"exemple-{choix}"
        if st.session_state.get("analyse", {}).get("cle") != cle:
            installer_analyse(dict(exemple, cle=cle, pages=None))
        st.caption("Analyse déjà calculée avec le moteur gratuit : aucun téléchargement nécessaire.")

    elif source == "📄 Importer un rapport PDF":
        fichier = st.file_uploader("Document d'enregistrement universel (PDF public)", type="pdf")
        if fichier is not None:
            try:
                with st.spinner("Lecture du PDF… (jusqu'à 30 s pour un gros rapport)"):
                    pages = lire_pdf(fichier.getvalue())
            except Exception as erreur:
                st.error(f"Impossible de lire ce PDF : {erreur}")
                st.stop()
            resume = resume_lecture(pages)
            st.caption(f"{resume['nb_pages']} pages lues · {resume['nb_pages_vides']} sans texte")
            suggestion = suggerer_plage(pages)
            if suggestion:
                st.success(f"Chapitre « Facteurs de risque » détecté : pages {suggestion[0]} à {suggestion[1]}.")
            debut_def, fin_def = suggestion or (1, min(resume["nb_pages"], 30))
            c1, c2 = st.columns(2)
            debut = c1.number_input("De la page", 1, resume["nb_pages"], debut_def)
            fin = c2.number_input("à la page", 1, resume["nb_pages"], fin_def)
            # Devine le nom à partir du fichier : « societe_generale_urd_2025.pdf » -> « Societe Generale »
            mots_nom = re.split(r"[_\-\s]+", Path(fichier.name).stem)
            mots_nom = [m for m in mots_nom if not re.fullmatch(r"\d+|urd|ddr|dеu|rapport|annuel|fr|vf", m.lower())]
            entite = st.text_input("Nom de l'entité", value=" ".join(mots_nom[:3]).title())

            moteurs = ["Gratuit (règles, sans IA)"]
            if cle_ia_disponible():
                moteurs.append("IA Claude (payant)")
            moteur = st.radio("Moteur d'analyse", moteurs,
                              help="Le moteur gratuit repère les intitulés de risques du document et les "
                                   "note avec des règles explicables. L'IA Claude n'apparaît que si une "
                                   "clé API est configurée.")
            if debut > fin:
                st.error("La première page doit être avant la dernière.")
            elif st.button("🚀 Lancer l'analyse", type="primary", width="stretch"):
                selection = [p for p in pages if debut <= p["page"] <= fin]
                with st.spinner("Analyse en cours…"):
                    try:
                        if moteur.startswith("Gratuit"):
                            risques, infos = analyser_risques_gratuit(fichier.getvalue(), debut, fin, selection)
                        else:
                            from analyse import ErreurAnalyse, analyser_risques
                            try:
                                risques, infos = analyser_risques(selection)
                            except ErreurAnalyse as e:
                                st.error(str(e)); st.stop()
                    except Exception as e:
                        st.error(f"L'analyse a échoué : {e}"); st.stop()
                    risques = verifier_extraits(risques, selection)
                installer_analyse({
                    "cle": f"pdf-{fichier.name}-{fichier.size}-{debut}-{fin}-{moteur}",
                    "contexte": {"entite": entite, "document": fichier.name, "pages": f"{debut} à {fin}",
                                 "debut": debut, "fin": fin, "source": "pdf"},
                    "infos": infos, "risques": risques, "pages": selection})
                st.rerun()

    else:
        sauvegarde = st.file_uploader("Fichier de sauvegarde (.json)", type="json")
        if sauvegarde is not None:
            cle = f"sauvegarde-{sauvegarde.name}-{sauvegarde.size}"
            if st.session_state.get("analyse", {}).get("cle") != cle:
                try:
                    analyse_ouverte, notes = ouvrir(sauvegarde.getvalue())
                    installer_analyse(dict(analyse_ouverte, cle=cle, pages=None), notes)
                except ValueError as e:
                    st.error(str(e))

    st.divider()
    st.caption("⚠️ **Outil d'aide à l'analyse.** Les résultats doivent être vérifiés et validés par un "
               "professionnel du risque. Données publiques uniquement.")


# --- Onglets ---------------------------------------------------------------------------
onglets = st.tabs(["🏠 Accueil", "🔎 Risques", "🧭 Matrice", "📊 Tableau de bord", "💬 Questions",
                   "📰 Signaux faibles", "⚖️ Comparer", "📄 Rapports & exports", "📚 Glossaire"])
(t_accueil, t_risques, t_matrice, t_tableau, t_questions, t_signaux, t_comparer, t_rapports,
 t_glossaire) = onglets

analyse = st.session_state.get("analyse")

# --- Accueil (toujours visible) ----------------------------------------------------------
with t_accueil:
    st.subheader("Comment ça marche")
    colonnes = st.columns(4)
    etapes = [("1", "Choisir un rapport", "Un exemple prêt à l'emploi (AXA, Société Générale) ou ton propre "
                                           "document d'enregistrement universel en PDF."),
              ("2", "Identifier les risques", "Chaque risque est repéré dans le chapitre « Facteurs de "
                                              "risque » et justifié par un extrait vérifié mot pour mot."),
              ("3", "Évaluer", "Notes de probabilité et d'impact proposées puis corrigées par toi : la "
                               "matrice de criticité se met à jour."),
              ("4", "Partager", "Rapport PDF, registre Excel, sauvegarde de l'analyse, veille "
                                "d'actualité et comparaison entre entreprises.")]
    for colonne, (n, titre, texte) in zip(colonnes, etapes):
        colonne.markdown(f'<div class="carte"><div class="etape">{n}</div><h4>{titre}</h4><p>{texte}</p></div>',
                         unsafe_allow_html=True)
    st.write("")
    if analyse:
        ctx = analyse["contexte"]
        st.success(f"Analyse chargée : **{ctx['entite']}** — {ctx['document']} (pages {ctx['pages']}). "
                   "Parcours les onglets ci-dessus pour explorer les résultats.")
    else:
        st.info("👈 Commence par choisir une source dans le menu de gauche.")
    with st.expander("Méthode et garanties"):
        st.markdown(
            "- **Règle de preuve** : chaque risque est appuyé par un extrait du document, avec sa page.\n"
            "- **Vérification automatique** : chaque extrait est recherché dans le PDF ; un extrait "
            "introuvable fait écarter le risque.\n"
            "- **Notation explicable** : chaque note de probabilité et d'impact est justifiée par des "
            "règles lisibles (ordre de présentation, vocabulaire, risques déjà matérialisés…).\n"
            "- **L'analyste décide** : toutes les notes sont modifiables ; le rapport indique qui a noté quoi.\n"
            "- **100 % gratuit** : aucun abonnement ni clé API ; l'IA Claude n'est qu'une option.")

if not analyse:
    for onglet in onglets[1:-1]:
        with onglet:
            st.info("👈 Choisis d'abord une source dans le menu de gauche (un exemple suffit).")
    with t_glossaire:
        st.subheader("Référentiels")
        for nom, texte in REFERENTIELS.items():
            with st.expander(nom):
                st.write(texte)
        st.subheader("Notions clés")
        for nom, texte in NOTIONS.items():
            with st.expander(nom):
                st.write(texte)
    st.stop()

# --- Données communes à tous les onglets -------------------------------------------------
contexte, infos, risques = analyse["contexte"], analyse["infos"], analyse["risques"]
retenus = numeroter([r for r in risques if r["verification"] != INTROUVABLE])
ecartes = [r for r in risques if r["verification"] == INTROUVABLE]
notes_chargees = st.session_state.get("notes_chargees", {})


def matrice_html(risques_evalues):
    """Dessine la grille 4×4 en HTML : couleur de la case = niveau de criticité."""
    cases = matrice(risques_evalues)
    titres = {r["id"]: r["titre"].replace('"', "'") for r in risques_evalues}
    style = ("padding:8px;border:3px solid #f6f8fb;text-align:center;vertical-align:middle;"
             "color:#1a1a1a;width:21%;height:78px;font-size:0.9em;border-radius:10px;")
    html = ['<table style="border-collapse:separate;width:100%;max-width:860px;margin:auto">']
    for p in (4, 3, 2, 1):
        html.append(f'<tr><th style="padding:6px;text-align:right;width:16%;color:#1f3a5f">'
                    f"P{p} — {NIVEAUX[p]}</th>")
        for i in NOTES_POSSIBLES:
            contenu = " ".join(
                f'<span title="{titres[x]}" style="display:inline-block;margin:2px;padding:1px 7px;'
                f'border-radius:9px;background:rgba(255,255,255,.8);font-weight:600">{x}</span>'
                for x in cases[(p, i)])
            html.append(f'<td style="{style}background:{niveau(score(p, i))[2]}">{contenu}</td>')
        html.append("</tr>")
    html.append("<tr><th></th>" + "".join(
        f'<th style="padding:6px;text-align:center;color:#1f3a5f">I{i} — {NIVEAUX[i]}</th>'
        for i in NOTES_POSSIBLES) + "</tr></table>")
    return "".join(html)


# --- Matrice (écrit en premier : les notes servent à tous les autres onglets) -------------
with t_matrice:
    st.subheader("Notes de probabilité et d'impact")
    st.write("Les notes sont **proposées automatiquement**. **Corrige-les** si ton analyse diffère "
             "(double-clic sur une case) : la matrice, le tableau de bord et les rapports se mettent à jour.")
    with st.expander("Échelles de notation"):
        st.table(pd.DataFrame([{"Niveau": f"{n} — {NIVEAUX[n]}",
                                "Probabilité (horizon 1-3 ans)": ECHELLE_PROBABILITE[n],
                                "Impact": ECHELLE_IMPACT[n]} for n in NOTES_POSSIBLES]).set_index("Niveau"))
        st.caption("Criticité = probabilité × impact : 🟩 1-3 faible · 🟨 4-6 modérée · 🟧 8-9 élevée · "
                   "🟥 12-16 critique.")
    version = st.session_state.setdefault("version_notes", 0)
    depart = pd.DataFrame([{
        "N°": r["id"], "Risque": r["titre"],
        "Probabilité": notes_chargees.get(r["id"], (r["probabilite"], r["impact"]))[0],
        "Impact": notes_chargees.get(r["id"], (r["probabilite"], r["impact"]))[1],
        "Justification proposée": r["justification_notation"],
    } for r in retenus])
    notes = st.data_editor(
        depart, key=f"notes_{abs(hash(analyse['cle']))}_{version}", hide_index=True, width="stretch",
        disabled=["N°", "Risque", "Justification proposée"],
        column_config={
            "Probabilité": st.column_config.SelectboxColumn(options=list(NOTES_POSSIBLES), required=True,
                                                            width="small"),
            "Impact": st.column_config.SelectboxColumn(options=list(NOTES_POSSIBLES), required=True,
                                                       width="small"),
            "Justification proposée": st.column_config.TextColumn(width="large")})
    if st.button("↩️ Revenir aux notes proposées"):
        st.session_state["version_notes"] = version + 1
        st.session_state["notes_chargees"] = {}
        st.rerun()

    evalues = []
    for r, (_, ligne) in zip(retenus, notes.iterrows()):
        p = int(ligne["Probabilité"]) if pd.notna(ligne["Probabilité"]) else r["probabilite"]
        i = int(ligne["Impact"]) if pd.notna(ligne["Impact"]) else r["impact"]
        evalues.append(evaluer(dict(r, probabilite=p, impact=i, probabilite_ia=r["probabilite"],
                                    impact_ia=r["impact"], ajuste=(p, i) != (r["probabilite"], r["impact"]))))

    st.subheader("Matrice probabilité × impact")
    st.caption("Lignes : probabilité (de bas en haut) · Colonnes : impact (de gauche à droite). "
               "Survole un numéro pour voir le nom du risque.")
    st.markdown(matrice_html(evalues), unsafe_allow_html=True)

    st.subheader("Classement par criticité")
    st.dataframe(pd.DataFrame([{
        "Rang": rang, "N°": r["id"], "Risque": r["titre"],
        "Criticité": f"{r['pastille']} {r['score']} — {r['niveau']}",
        "P × I": f"{r['probabilite']} × {r['impact']}",
        "Notes": f"👤 Ajustées ({r['probabilite_ia']} × {r['impact_ia']} proposé)" if r["ajuste"] else "⚙️ Proposées",
        "Catégorie": LIBELLES[r["categorie"]],
    } for rang, r in enumerate(classement(evalues), start=1)]), hide_index=True, width="stretch")

par_id = {r["id"]: r for r in evalues}

# --- Risques ------------------------------------------------------------------------------
with t_risques:
    moteur_utilise = infos.get("modele", "")
    st.caption(f"Entité : **{contexte['entite']}** · Document : {contexte['document']} · Pages "
               f"{contexte['pages']} · Moteur : {moteur_utilise}"
               + (f" · Coût : {infos['cout_estime_dollars']} $" if infos.get("cout_estime_dollars") else " · Coût : 0 €"))
    nb_corrigees = sum(r["verification"] == PAGE_CORRIGEE for r in risques)
    message = (f"Vérification des extraits : {len(retenus)}/{len(risques)} retrouvés dans le document"
               + (f" (dont {nb_corrigees} avec page corrigée)" if nb_corrigees else "") + ".")
    (st.warning if ecartes else st.success)(message)

    c = st.columns(4)
    c[0].metric("Risques retenus", len(retenus))
    for colonne, (code, libelle) in zip(c[1:], LIBELLES.items()):
        colonne.metric(libelle + "s", sum(r["categorie"] == code for r in retenus))

    f1, f2, f3 = st.columns([2, 2, 3])
    choix_cat = f1.multiselect("Catégories", list(LIBELLES), default=list(LIBELLES), format_func=LIBELLES.get)
    choix_niv = f2.multiselect("Criticité", ORDRE_NIVEAUX, default=ORDRE_NIVEAUX)
    filtre = f3.text_input("Rechercher un mot", placeholder="ex. cyber, taux, climat…")
    affiches = [par_id[r["id"]] for r in retenus
                if r["categorie"] in choix_cat and par_id[r["id"]]["niveau"] in choix_niv
                and (not filtre or filtre.lower() in (r["titre"] + r["description"] + r["extrait"]).lower())]

    st.dataframe(pd.DataFrame([{
        "N°": r["id"], "Risque": r["titre"], "Catégorie": LIBELLES[r["categorie"]],
        "Criticité": f"{r['pastille']} {r['score']}", "Page": r["page"],
        "Extrait": "🔁 Page corrigée" if r["verification"] == PAGE_CORRIGEE else "✅ Vérifié",
        "Référentiels": ", ".join(r["referentiels"]) or "—",
    } for r in affiches]), hide_index=True, width="stretch")

    st.subheader(f"Fiches détaillées ({len(affiches)})")
    for r in affiches:
        with st.expander(f"{r['pastille']} {r['id']} · {r['titre']} — {LIBELLES[r['categorie']]} (page {r['page']})"):
            st.write(r["description"])
            st.markdown(f"> « {r['extrait']} »")
            source_txt = f"Page {r['page']}"
            if r["verification"] == PAGE_CORRIGEE:
                source_txt += f" (page indiquée à l'origine : {r['page_citee']})"
            st.caption(f"✅ Extrait vérifié · {source_txt} · Référentiels : {', '.join(r['referentiels']) or 'aucun'}")
            st.markdown(f"**Notation :** probabilité {r['probabilite']} × impact {r['impact']} = "
                        f"**{r['score']} ({r['niveau']})**" + (" — 👤 ajustée par l'analyste" if r["ajuste"] else ""))
            st.caption(r["justification_notation"])
    if ecartes:
        with st.expander(f"❌ Risques écartés : extrait introuvable ({len(ecartes)})"):
            for r in ecartes:
                st.markdown(f"**{r['titre']}** (page indiquée : {r['page_citee']})  \n> « {r['extrait']} »")

# --- Tableau de bord ----------------------------------------------------------------------
with t_tableau:
    c = st.columns(5)
    c[0].metric("Risques", len(evalues))
    for colonne, nom in zip(c[1:], ORDRE_NIVEAUX):
        colonne.metric(f"{PASTILLES[nom]} {nom}", sum(r["niveau"] == nom for r in evalues))

    donnees = pd.DataFrame([{"Catégorie": LIBELLES[r["categorie"]], "Niveau": r["niveau"], "Score": r["score"],
                             "Risque": f"{r['id']} · {r['titre']}"} for r in evalues])
    echelle = alt.Scale(domain=ORDRE_NIVEAUX, range=[COULEURS[n] for n in ORDRE_NIVEAUX])
    g1, g2 = st.columns(2)
    with g1:
        st.markdown("**Risques par catégorie et par niveau**")
        st.altair_chart(alt.Chart(donnees).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
            x=alt.X("Catégorie:N", title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("count():Q", title="Nombre de risques"),
            color=alt.Color("Niveau:N", scale=echelle, sort=ORDRE_NIVEAUX),
            order=alt.Order("Score:Q", sort="descending"),
            tooltip=["Catégorie", "Niveau", "count()"]), width="stretch")
    with g2:
        st.markdown("**Top 10 des risques les plus critiques**")
        top = pd.DataFrame([{"Risque": f"{r['id']} · {r['titre'][:55]}", "Score": r["score"], "Niveau": r["niveau"]}
                            for r in classement(evalues)[:10]])
        st.altair_chart(alt.Chart(top).mark_bar(cornerRadiusTopRight=4, cornerRadiusBottomRight=4).encode(
            x=alt.X("Score:Q", scale=alt.Scale(domain=[0, 16])),
            y=alt.Y("Risque:N", sort="-x", title=None, axis=alt.Axis(labelLimit=330)),
            color=alt.Color("Niveau:N", scale=echelle, legend=None),
            tooltip=["Risque", "Score", "Niveau"]), width="stretch")
    refs = pd.Series([ref for r in evalues for ref in r["referentiels"]]).value_counts()
    g3, g4 = st.columns(2)
    with g3:
        st.markdown("**Référentiels mobilisés**")
        if len(refs):
            st.altair_chart(alt.Chart(refs.rename_axis("Référentiel").reset_index(name="Risques")).mark_bar(
                color="#3f7cb0", cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
                x=alt.X("Référentiel:N", sort="-y", title=None, axis=alt.Axis(labelAngle=0)),
                y="Risques:Q", tooltip=["Référentiel", "Risques"]), width="stretch")
        else:
            st.caption("Aucun référentiel cité.")
    with g4:
        st.markdown("**Criticité moyenne par catégorie**")
        moyenne = donnees.groupby("Catégorie")["Score"].mean().round(1).reset_index()
        st.altair_chart(alt.Chart(moyenne).mark_bar(color="#1f3a5f", cornerRadiusTopLeft=4,
                                                    cornerRadiusTopRight=4).encode(
            x=alt.X("Catégorie:N", title=None, axis=alt.Axis(labelAngle=0)),
            y=alt.Y("Score:Q", title="Score moyen (sur 16)", scale=alt.Scale(domain=[0, 16])),
            tooltip=["Catégorie", "Score"]), width="stretch")

# --- Questions au document (V4 gratuite) --------------------------------------------------
with t_questions:
    st.write("Pose une question : l'outil retrouve **les passages exacts du document** qui y répondent, "
             "avec leur page. Il ne rédige rien : la réponse est toujours une citation.")
    if analyse.get("pages"):
        passages = decouper_passages(analyse["pages"])
        st.caption(f"Recherche dans le texte complet des pages {contexte['pages']} ({len(passages)} passages).")
    else:
        passages = [{"page": r["page"], "texte": f"{r['titre']}. {r['extrait']} {r['description']}"} for r in retenus]
        st.caption("Pour un exemple ou une sauvegarde, la recherche porte sur les risques identifiés "
                   "(importe le PDF pour chercher dans tout le texte).")
    index = Index(passages)
    suggestions = ["risque climatique", "cyberattaque", "taux d'intérêt", "liquidité", "réglementation", "notation"]
    colonnes = st.columns(len(suggestions))
    for colonne, s in zip(colonnes, suggestions):
        if colonne.button(s, key=f"sugg_{s}"):
            st.session_state["question"] = s
    question = st.text_input("Ta question", key="question", placeholder="ex. Quelle est l'exposition au risque de change ?")
    if question:
        resultats = index.chercher(question, nombre=5)
        if not resultats:
            st.warning("Aucun passage trouvé. Essaie d'autres mots (ex. « taux » plutôt que « rendement »).")
        for n, res in enumerate(resultats, start=1):
            with st.container(border=True):
                st.markdown(f"**{n}. Page {res['page']}** · pertinence {res['score']}")
                st.markdown(surligner(res["texte"], res["termes"]))

# --- Signaux faibles (V5 gratuite) --------------------------------------------------------
with t_signaux:
    st.write("Veille d'actualité gratuite (Google Actualités) : les articles récents sur l'entité sont "
             "classés par thème de risque et reliés aux risques du rapport.")
    v1, v2 = st.columns([3, 1])
    requete = v1.text_input("Recherche", value=contexte["entite"])
    if v2.button("🔄 Lancer la veille", type="primary", width="stretch"):
        st.session_state["veille"] = requete
    if st.session_state.get("veille"):
        try:
            with st.spinner("Lecture de l'actualité…"):
                articles = actualites(st.session_state["veille"])
        except Exception as e:
            st.error(f"Actualité indisponible pour le moment ({e.__class__.__name__}). Réessaie plus tard.")
            articles = []
        if articles:
            signaux = analyser_signaux(articles, evalues)
            c = st.columns(4)
            c[0].metric("Articles analysés", len(signaux))
            c[1].metric("🔴 Signaux forts", sum(s["signal"] == "Fort" for s in signaux))
            c[2].metric("🟠 Signaux faibles", sum(s["signal"] == "Faible" for s in signaux))
            c[3].metric("⚪ Sans thème de risque", sum(s["signal"] == "Neutre" for s in signaux))
            st.caption("🔴 Fort : touche un risque déjà élevé ou critique du rapport · 🟠 Faible : thème de "
                       "risque sur un sujet peu critique ou absent du rapport — **à examiner** · ⚪ Neutre.")
            themes = pd.Series([t for s in signaux for t in s["themes"]]).value_counts()
            if len(themes):
                st.altair_chart(alt.Chart(themes.rename_axis("Thème").reset_index(name="Articles")).mark_bar(
                    color="#e07b39", cornerRadiusTopRight=4, cornerRadiusBottomRight=4).encode(
                    x="Articles:Q", y=alt.Y("Thème:N", sort="-x", title=None)), width="stretch")
            voir_neutres = st.toggle("Afficher aussi les articles sans thème de risque")
            icones = {"Fort": "🔴", "Faible": "🟠", "Neutre": "⚪"}
            for s in sorted(signaux, key=lambda s: ["Fort", "Faible", "Neutre"].index(s["signal"])):
                if s["signal"] == "Neutre" and not voir_neutres:
                    continue
                date_txt = s["date"].strftime("%d/%m/%Y") if s["date"] else "date inconnue"
                lies = ", ".join(f"{i} ({par_id[i]['titre'][:40]})" for i in s["risques_lies"]) or "aucun"
                st.markdown(f"{icones[s['signal']]} **[{s['titre']}]({s['lien']})**  \n"
                            f"<small>{s['source']} · {date_txt} · Thèmes : {', '.join(s['themes']) or '—'} · "
                            f"Risques liés : {lies}</small>", unsafe_allow_html=True)
    else:
        st.info("Clique sur « Lancer la veille » pour lire l'actualité récente (connexion internet requise).")

# --- Comparer ----------------------------------------------------------------------------------
with t_comparer:
    st.write("Compare le profil de risque de deux entreprises (notes proposées, ou tes notes pour "
             "l'analyse en cours).")
    candidats = {}
    if not analyse["cle"].startswith("exemple-"):
        candidats[f"Analyse en cours — {contexte['entite']}"] = evalues
    for nom, chemin in EXEMPLES.items():
        if analyse["cle"] == f"exemple-{nom}":
            candidats[nom] = evalues
        else:
            ex = charger_exemple(str(chemin))
            candidats[nom] = [evaluer(dict(r, probabilite_ia=r["probabilite"], impact_ia=r["impact"], ajuste=False))
                              for r in numeroter([r for r in ex["risques"] if r["verification"] != INTROUVABLE])]
    noms = list(candidats)
    a1, a2 = st.columns(2)
    gauche = a1.selectbox("Entreprise A", noms, index=0)
    droite = a2.selectbox("Entreprise B", noms, index=1 if len(noms) > 1 else 0)
    lignes = []
    for nom in (gauche, droite):
        for r in candidats[nom]:
            lignes.append({"Entreprise": nom.split(" — ")[0], "Catégorie": LIBELLES[r["categorie"]],
                           "Niveau": r["niveau"], "Score": r["score"]})
    comp = pd.DataFrame(lignes)
    c = st.columns(2)
    for colonne, nom in zip(c, (gauche, droite)):
        rs = candidats[nom]
        with colonne:
            st.markdown(f"#### {nom.split(' — ')[0]}")
            m = st.columns(3)
            m[0].metric("Risques", len(rs))
            m[1].metric("Critiques + élevés", sum(r["niveau"] in ("Critique", "Élevée") for r in rs))
            m[2].metric("Criticité moyenne", f"{sum(r['score'] for r in rs) / max(1, len(rs)):.1f}")
            for r in classement(rs)[:5]:
                st.markdown(f"{r['pastille']} **{r['score']}** — {r['titre'][:70]}")
    st.markdown("**Nombre de risques par catégorie**")
    st.altair_chart(alt.Chart(comp).mark_bar().encode(
        x=alt.X("Catégorie:N", title=None, axis=alt.Axis(labelAngle=0)), xOffset="Entreprise:N",
        y=alt.Y("count():Q", title="Risques"), color=alt.Color("Entreprise:N", scale=alt.Scale(
            range=["#1f3a5f", "#e07b39"])), tooltip=["Entreprise", "Catégorie", "count()"]), width="stretch")
    st.caption("À lire avec prudence : les entreprises ne découpent pas leurs risques de la même façon "
               "(une banque et un assureur ont des métiers différents).")

# --- Rapports & exports ----------------------------------------------------------------------
with t_rapports:
    st.write("Tous les exports reprennent **l'état actuel** de l'analyse, y compris tes corrections de notes.")
    e1, e2 = st.columns(2)
    entite_rapport = e1.text_input("Entité (page de garde)", value=contexte["entite"])
    analyste = e2.text_input("Analyste (facultatif)", placeholder="ton nom")
    ctx_export = {"entite": entite_rapport, "analyste": analyste, "document": contexte["document"],
                  "pages": contexte["pages"], "modele": infos.get("modele", MOTEUR),
                  "date": date.today().strftime("%d/%m/%Y")}
    base = f"{nom_fichier(entite_rapport)}_{date.today().isoformat()}"
    # Empreinte de l'état actuel : si les notes ou la page de garde changent, le PDF n'est plus à jour.
    empreinte = (analyse["cle"], entite_rapport, analyste, tuple((r["id"], r["probabilite"], r["impact"]) for r in evalues))

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown('<div class="carte"><h4>📄 Rapport PDF</h4><p>Synthèse, méthodologie, matrice, classement, '
                    'fiches détaillées avec extraits vérifiés.</p></div>', unsafe_allow_html=True)
        synthese_ia = False
        if cle_ia_disponible():
            synthese_ia = st.toggle("Synthèse rédigée par l'IA Claude (payant)", value=False)
        if st.button("Générer le rapport PDF", type="primary", width="stretch"):
            with st.spinner("Préparation du rapport…"):
                if synthese_ia:
                    from analyse import ErreurAnalyse
                    from synthese import rediger_synthese
                    try:
                        synthese, _ = rediger_synthese(evalues, ctx_export)
                    except ErreurAnalyse as e:
                        st.error(str(e)); synthese = None
                else:
                    synthese, _ = rediger_synthese_gratuite(evalues, ctx_export)
                if synthese:
                    st.session_state["rapport"] = (empreinte, generer_rapport_pdf(evalues, ecartes, synthese, ctx_export))
        rapport = st.session_state.get("rapport")
        if rapport and rapport[0] == empreinte:
            st.download_button("⬇️ Télécharger le PDF", rapport[1], f"rapport_risques_{base}.pdf",
                               "application/pdf", width="stretch")
        elif rapport:
            st.warning("Les notes ou la page de garde ont changé : génère à nouveau le rapport.")
    with c2:
        st.markdown('<div class="carte"><h4>📊 Registre Excel</h4><p>Le registre des risques au format des '
                    'équipes risques : une ligne par risque, filtrable.</p></div>', unsafe_allow_html=True)
        st.download_button("⬇️ Télécharger le registre Excel", registre_excel(evalues, ecartes, ctx_export),
                           f"registre_risques_{base}.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    with c3:
        st.markdown('<div class="carte"><h4>💾 Sauvegarde</h4><p>Garde ton analyse et tes notes pour la '
                    'rouvrir plus tard (menu de gauche → « Rouvrir une sauvegarde »).</p></div>',
                    unsafe_allow_html=True)
        a_sauver = dict(analyse, contexte=dict(contexte, entite=entite_rapport))
        st.download_button("⬇️ Télécharger la sauvegarde", sauvegarder(
            a_sauver, {r["id"]: [r["probabilite"], r["impact"]] for r in evalues if r["ajuste"]}),
            f"analyse_{base}.json", "application/json", width="stretch")

# --- Glossaire -----------------------------------------------------------------------------
with t_glossaire:
    st.subheader("Référentiels")
    for nom, texte in REFERENTIELS.items():
        with st.expander(nom):
            st.write(texte)
    st.subheader("Notions clés")
    for nom, texte in NOTIONS.items():
        with st.expander(nom):
            st.write(texte)
