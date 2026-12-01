"""
Les pages de l'appli. Chaque fonction dessine une page ; app.py les range dans
le menu de navigation. Les données viennent de etat.py, le design de ui.py.
"""

import io
import re
import unicodedata
from datetime import date
from html import escape
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

import etat
import ui
from criticite import NOTES_POSSIBLES, classement
from exports import ouvrir, registre_excel, sauvegarder
from glossaire import NOTIONS, REFERENTIELS
from lecture_pdf import extraire_pages, resume_lecture, suggerer_plage
from moteur_regles import MOTEUR, analyser_risques_gratuit
from prompts import ECHELLE_IMPACT, ECHELLE_PROBABILITE, NIVEAUX
from rapport_pdf import generer_rapport_pdf
from recherche import Index, decouper_passages, surligner
from signaux import analyser_signaux, recuperer_actualites
from synthese_regles import rediger_synthese_gratuite
from verification import PAGE_CORRIGEE, verifier_extraits

PAGES = {}  # rempli par app.py : {"vue": page, "registre": page, …} pour naviguer d'une page à l'autre
ECHELLE_COULEURS = alt.Scale(domain=ui.ORDRE_NIVEAUX, range=[ui.COULEURS[n] for n in ui.ORDRE_NIVEAUX])


# --- Outils communs ----------------------------------------------------------------------

def nom_fichier(texte):
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "_", texte.lower()).strip("_") or "entite"


def cle_ia_disponible():
    """L'option payante (IA Claude) n'apparaît que si une clé API est configurée."""
    import os
    try:
        import analyse  # noqa: F401  (charge le fichier .env s'il existe)
        return bool(os.environ.get("ANTHROPIC_API_KEY") or st.secrets.get("ANTHROPIC_API_KEY", ""))
    except Exception:
        return bool(os.environ.get("ANTHROPIC_API_KEY"))


@st.cache_data(show_spinner=False)
def lire_pdf(contenu_pdf: bytes):
    return extraire_pages(io.BytesIO(contenu_pdf))


@st.cache_data(show_spinner=False, ttl=3600)
def actualites(requete: str):
    return recuperer_actualites(requete)


def puces_contexte():
    a = etat.analyse()
    total = len(a["risques"])
    verifies = len(etat.retenus())
    cout = a["infos"].get("cout_estime_dollars") or 0
    return [(a["contexte"]["entite"], "info"), (f"✓ {verifies}/{total} extraits vérifiés", "ok"),
            (f"Coût : {cout} $" if cout else "Gratuit", "")]


def graphique_categories(risques, hauteur=260):
    donnees = pd.DataFrame([{"Catégorie": ui.LIBELLES[r["categorie"]], "Niveau": r["niveau"], "Score": r["score"]}
                            for r in risques])
    return alt.Chart(donnees, height=hauteur).mark_bar(cornerRadiusTopLeft=5, cornerRadiusTopRight=5).encode(
        x=alt.X("Catégorie:N", title=None, axis=alt.Axis(labelAngle=0, labelOverlap=False, labelFontSize=10)),
        y=alt.Y("count():Q", title="Nombre de risques"),
        color=alt.Color("Niveau:N", scale=ECHELLE_COULEURS, sort=ui.ORDRE_NIVEAUX,
                        legend=alt.Legend(orient="bottom", title=None)),
        order=alt.Order("Score:Q", sort="descending"),
        tooltip=["Catégorie", "Niveau", alt.Tooltip("count():Q", title="Risques")]).configure_view(strokeWidth=0)


# --- Nouvelle analyse --------------------------------------------------------------------

def page_nouvelle_analyse():
    ui.entete("Nouvelle analyse", "Ouvre un exemple, importe le rapport d'une entreprise ou reprends une sauvegarde.")
    mode = st.segmented_control("Source", ["📚 Exemples", "📄 Importer un rapport PDF", "💾 Rouvrir une sauvegarde"],
                                default="📚 Exemples", label_visibility="collapsed")

    if mode == "📚 Exemples" or mode is None:
        st.write("Analyses déjà calculées sur des rapports réels : idéal pour découvrir l'outil.")
        colonnes = st.columns(len(etat.EXEMPLES))
        for colonne, (nom, info) in zip(colonnes, etat.EXEMPLES.items()):
            with colonne.container(border=True):
                st.markdown(f"#### {nom}")
                st.markdown(f'<span class="puce info">{info["secteur"]}</span>', unsafe_allow_html=True)
                st.caption(info["description"])
                if st.button("Ouvrir l'analyse", key=f"ouvrir_{nom}", type="primary", width="stretch"):
                    etat.ouvrir_exemple(nom)
                    st.toast(f"Analyse {nom} chargée", icon="✅")
                    st.switch_page(PAGES["vue"])

    elif mode == "📄 Importer un rapport PDF":
        with st.container(border=True):
            st.markdown("**1 · Le rapport**")
            fichier = st.file_uploader("Document d'enregistrement universel (PDF public, en français)", type="pdf")
            st.caption("Où le trouver ? Sur le site de l'entreprise, rubrique « Investisseurs » ou « Finance », "
                       "puis « Document d'enregistrement universel ».")
        if fichier is None:
            return
        try:
            with st.spinner("Lecture du PDF… (jusqu'à une minute pour un gros rapport)"):
                pages = lire_pdf(fichier.getvalue())
        except Exception as erreur:
            st.error(f"Impossible de lire ce PDF : {erreur}")
            return
        resume = resume_lecture(pages)
        suggestion = suggerer_plage(pages)

        with st.container(border=True):
            st.markdown("**2 · Les pages à analyser**")
            st.caption(f"{resume['nb_pages']} pages lues · {resume['nb_pages_vides']} sans texte (scannées)")
            if suggestion:
                st.success(f"Chapitre « Facteurs de risque » détecté : pages {suggestion[0]} à {suggestion[1]}.")
            else:
                st.error(
                    "**Aucun chapitre « Facteurs de risque » dans ce document.** Ce n'est sans doute pas un "
                    "**document d'enregistrement universel** (URD), mais un autre document financier "
                    "(comptes annuels, communiqué de résultats, présentation…) : l'analyse trouvera très peu "
                    "de risques, voire aucun.\n\n"
                    "👉 Télécharge plutôt l'URD de l'entreprise : site de l'entreprise › Investisseurs › "
                    "Publications › « Document d'enregistrement universel ». Si c'est bien un URD, indique "
                    "ci-dessous les pages du chapitre des risques en t'aidant du sommaire.")
            debut_def, fin_def = suggestion or (1, min(resume["nb_pages"], 30))
            c1, c2, c3 = st.columns([1, 1, 2])
            debut = c1.number_input("De la page", 1, resume["nb_pages"], debut_def)
            fin = c2.number_input("À la page", 1, resume["nb_pages"], fin_def)
            mots_nom = [m for m in re.split(r"[_\-\s]+", Path(fichier.name).stem)
                        if not re.fullmatch(r"\d+|urd|ddr|rapport|annuel|fr|vf", m.lower())]
            entite = c3.text_input("Nom de l'entreprise", value=" ".join(mots_nom[:3]).title())

        with st.container(border=True):
            st.markdown("**3 · Lancer**")
            moteurs = ["Gratuit (règles, sans IA)"] + (["IA Claude (payant)"] if cle_ia_disponible() else [])
            moteur = st.radio("Moteur d'analyse", moteurs, horizontal=True,
                              help="Le moteur gratuit repère les intitulés de risques en gras et les note avec "
                                   "des règles explicables. L'IA Claude n'apparaît que si une clé API est configurée.")
            if debut > fin:
                st.error("La première page doit être avant la dernière.")
                return
            if st.button("🚀 Lancer l'analyse", type="primary"):
                selection = [p for p in pages if debut <= p["page"] <= fin]
                with st.status("Analyse en cours…", expanded=True) as statut:
                    st.write("Identification des facteurs de risque…")
                    try:
                        if moteur.startswith("Gratuit"):
                            risques, infos = analyser_risques_gratuit(fichier.getvalue(), debut, fin, selection)
                        else:
                            from analyse import analyser_risques
                            risques, infos = analyser_risques(selection)
                    except Exception as e:
                        statut.update(label="L'analyse a échoué", state="error")
                        st.error(str(e))
                        return
                    st.write(f"{len(risques)} risques trouvés. Vérification des extraits dans le PDF…")
                    risques = verifier_extraits(risques, selection)
                    statut.update(label="Analyse terminée", state="complete")
                if not risques:
                    st.warning("Aucun risque trouvé sur ces pages : vérifie la plage de pages dans le sommaire.")
                    return
                etat.installer({
                    "cle": f"pdf-{fichier.name}-{fichier.size}-{debut}-{fin}-{moteur}",
                    "contexte": {"entite": entite, "document": fichier.name, "pages": f"{debut} à {fin}",
                                 "debut": debut, "fin": fin, "source": "pdf"},
                    "infos": infos, "risques": risques, "pages": selection})
                st.toast(f"Analyse de {entite} terminée", icon="✅")
                st.switch_page(PAGES["vue"])

    else:
        with st.container(border=True):
            sauvegarde = st.file_uploader("Fichier de sauvegarde (.json)", type="json")
            st.caption("Une sauvegarde se télécharge depuis la page « Rapports & exports ». Elle contient "
                       "l'analyse et tes corrections de notes.")
        if sauvegarde is not None:
            try:
                analyse_ouverte, notes = ouvrir(sauvegarde.getvalue())
            except ValueError as e:
                st.error(str(e))
                return
            etat.installer(dict(analyse_ouverte, cle=f"sauvegarde-{sauvegarde.name}-{sauvegarde.size}", pages=None),
                           notes)
            st.toast("Sauvegarde rouverte", icon="✅")
            st.switch_page(PAGES["vue"])


# --- Vue d'ensemble -------------------------------------------------------------------------

def page_vue_ensemble():
    a, ev = etat.analyse(), etat.evalues()
    ctx = a["contexte"]
    ui.entete("Vue d'ensemble", f"{ctx['document']} · pages {ctx['pages']}", puces_contexte())
    if len(ev) < 5 and ctx.get("source") == "pdf":
        # Un URD présente habituellement 15 à 40 facteurs de risque : en trouver si peu est suspect.
        st.warning(
            f"**Seulement {len(ev)} risque(s) trouvé(s) : c'est inhabituel.** Un document d'enregistrement "
            "universel présente en général 15 à 40 facteurs de risque. Causes probables :\n"
            "- le PDF n'est **pas un URD** (comptes annuels, communiqué, présentation…) ;\n"
            "- la **plage de pages** ne couvre pas le chapitre « Facteurs de risque » (vérifie le sommaire) ;\n"
            "- le rapport est mis en page différemment (intitulés des risques pas en gras).")
    if not ev:
        return

    nb = {n: sum(r["niveau"] == n for r in ev) for n in ui.ORDRE_NIVEAUX}
    total = len(a["risques"])
    ui.rangee_kpi([("Risques retenus", len(ev), f"sur {total} proposés", ui.BLEU_CLAIR),
                   ("Critiques", nb["Critique"], "score 12 à 16", ui.COULEURS["Critique"]),
                   ("Élevés", nb["Élevée"], "score 8 à 9", ui.COULEURS["Élevée"]),
                   ("Modérés", nb["Modérée"], "score 4 à 6", ui.COULEURS["Modérée"]),
                   ("Notes ajustées", sum(r["ajuste"] for r in ev), "par l'analyste", ui.BLEU)])
    st.write("")

    gauche, droite = st.columns([3, 2], gap="large")
    synthese, _ = rediger_synthese_gratuite(ev, {"document": ctx["document"], "pages": ctx["pages"]})
    with gauche:
        ui.titre_carte("Synthèse")
        with st.container(border=True):
            st.write(synthese["vue_ensemble"])
            if synthese["points_attention"]:
                st.markdown("**Points d'attention**")
                for point in synthese["points_attention"]:
                    st.markdown(f"- {point}")
            st.caption("Synthèse calculée automatiquement à partir des risques retenus et de leurs notes.")
    with droite:
        ui.titre_carte("Matrice de criticité")
        with st.container(border=True):
            ui.matrice_html(ev, compacte=True)
            st.caption("Nombre de risques par case (détail au survol).")
            st.page_link(PAGES["matrice"], label="Ouvrir la matrice et ajuster les notes", icon=":material/arrow_forward:")

    gauche, droite = st.columns([3, 2], gap="large")
    with gauche:
        ui.titre_carte("Risques prioritaires")
        ui.liste_risques(classement(ev)[:6])
        st.page_link(PAGES["registre"], label="Voir tout le registre des risques", icon=":material/arrow_forward:")
    with droite:
        ui.titre_carte("Répartition par catégorie")
        with st.container(border=True):
            st.altair_chart(graphique_categories(ev, 240), width="stretch")


# --- Registre des risques ---------------------------------------------------------------------

def fiche_risque(r):
    cat = f'{ui.ICONES_CAT[r["categorie"]]} {ui.LIBELLES[r["categorie"]]}'
    verif = "🔁 Page corrigée" if r["verification"] == PAGE_CORRIGEE else "✓ Extrait vérifié"
    refs = "".join(f'<span class="puce info">{escape(x)}</span> ' for x in r["referentiels"]) or \
        '<span class="puce">Aucun référentiel</span>'
    note = f"Probabilité {r['probabilite']} × Impact {r['impact']}"
    if r["ajuste"]:
        note += f" — ajustée par l'analyste (proposé : {r['probabilite_ia']} × {r['impact_ia']})"
    with st.container(border=True):
        st.markdown(f'{ui.badge(r["niveau"], r["score"])} <span class="puce">{cat}</span> '
                    f'<span class="puce">Page {r["page"]}</span> <span class="puce ok">{verif}</span>',
                    unsafe_allow_html=True)
        st.markdown(f'<div class="fiche-titre">{r["id"]} · {escape(r["titre"])}</div>', unsafe_allow_html=True)
        st.write(r["description"])
        st.markdown(f'<div class="citation">« {escape(r["extrait"])} »</div>', unsafe_allow_html=True)
        st.caption(f"Source : page {r['page']}" + (f" (page indiquée à l'origine : {r['page_citee']})"
                                                   if r["verification"] == PAGE_CORRIGEE else ""))
        st.markdown(f"**Notation** · {note}")
        st.caption(r["justification_notation"])
        st.markdown(refs, unsafe_allow_html=True)


def page_registre():
    ev = etat.evalues()
    ui.entete("Registre des risques", "Clique sur une ligne pour afficher la fiche détaillée du risque.",
              puces_contexte())
    f1, f2 = st.columns(2)
    categories = f1.pills("Catégories", list(ui.LIBELLES), default=list(ui.LIBELLES), selection_mode="multi",
                          format_func=lambda c: f"{ui.ICONES_CAT[c]} {ui.LIBELLES[c]}")
    niveaux = f2.pills("Criticité", ui.ORDRE_NIVEAUX, default=ui.ORDRE_NIVEAUX, selection_mode="multi")
    recherche = st.text_input("Rechercher", placeholder="Rechercher un mot : cyber, taux, climat…",
                              label_visibility="collapsed")
    affiches = [r for r in classement(ev) if r["categorie"] in (categories or []) and r["niveau"] in (niveaux or [])
                and (not recherche or recherche.lower() in (r["titre"] + r["description"] + r["extrait"]).lower())]
    if not affiches:
        st.info("Aucun risque ne correspond à ces filtres.")
        return

    gauche, droite = st.columns([1.35, 1], gap="large")
    with gauche:
        tableau = pd.DataFrame([{
            "N°": r["id"],
            "Criticité": f'{r["pastille"]} {r["score"]} · {r["niveau"]}' + (" 👤" if r["ajuste"] else ""),
            "Risque": r["titre"],
        } for r in affiches])
        choix = st.dataframe(
            tableau, hide_index=True, width="stretch", height=min(38 * len(affiches) + 40, 620),
            on_select="rerun", selection_mode="single-row", key="table_registre",
            column_config={"N°": st.column_config.TextColumn(width="small"),
                           "Risque": st.column_config.TextColumn(width="large"),
                           "Criticité": st.column_config.TextColumn(width="medium")})
        st.caption(f"{len(affiches)} risque(s) affiché(s), du plus critique au moins critique. "
                   "👤 = note ajustée par l'analyste.")
    lignes = choix.selection.rows if choix and choix.selection else []
    with droite:
        fiche_risque(affiches[lignes[0]] if lignes else affiches[0])

    exclus = etat.ecartes()
    if exclus:
        with st.expander(f"❌ Risques écartés : extrait introuvable dans le document ({len(exclus)})"):
            for r in exclus:
                st.markdown(f"**{r['titre']}** (page indiquée : {r['page_citee']})")
                st.markdown(f'<div class="citation">« {escape(r["extrait"])} »</div>', unsafe_allow_html=True)


# --- Matrice de criticité ------------------------------------------------------------------------

def page_matrice():
    ev = etat.evalues()
    ui.entete("Matrice de criticité", "Probabilité × impact. Ajuste les notes dans le tableau : la matrice se met à jour.",
              puces_contexte())
    gauche, droite = st.columns([3, 1.3], gap="large")
    with gauche:
        with st.container(border=True):
            ui.matrice_html(ev)
            st.caption("Survole un numéro pour voir le nom du risque. P = probabilité (horizon 1 à 3 ans), "
                       "I = impact.")
    with droite:
        with st.container(border=True):
            st.markdown("**Niveaux**")
            seuils = {"Critique": "12 à 16", "Élevée": "8 à 9", "Modérée": "4 à 6", "Faible": "1 à 3"}
            for n in ui.ORDRE_NIVEAUX:
                st.markdown(f'{ui.badge(n)} &nbsp; {seuils[n]} · **{sum(r["niveau"] == n for r in ev)}** risque(s)',
                            unsafe_allow_html=True)
            st.divider()
            nb_ajustes = sum(r["ajuste"] for r in ev)
            st.markdown(f"**{nb_ajustes}** note(s) ajustée(s) par l'analyste")
            if st.button("↩️ Revenir aux notes proposées", disabled=nb_ajustes == 0, width="stretch"):
                etat.enregistrer_notes({})
                st.rerun()

    ui.titre_carte("Notes de chaque risque")
    with st.expander("Échelles de notation"):
        st.table(pd.DataFrame([{"Niveau": f"{n} · {NIVEAUX[n]}", "Probabilité": ECHELLE_PROBABILITE[n],
                                "Impact": ECHELLE_IMPACT[n]} for n in NOTES_POSSIBLES]).set_index("Niveau"))
    depart = pd.DataFrame([{
        "N°": r["id"], "Risque": r["titre"], "Probabilité": r["probabilite"], "Impact": r["impact"],
        "Proposé": f"{r['probabilite_ia']} × {r['impact_ia']}", "Justification de la proposition": r["justification_notation"],
    } for r in ev])
    empreinte = abs(hash((st.session_state.get("version_notes", 0), tuple(sorted(etat.notes().items())))))
    modifie = st.data_editor(
        depart, key=f"editeur_{empreinte}", hide_index=True, width="stretch",
        disabled=["N°", "Risque", "Proposé", "Justification de la proposition"],
        column_config={
            "Probabilité": st.column_config.SelectboxColumn(options=list(NOTES_POSSIBLES), required=True, width="small"),
            "Impact": st.column_config.SelectboxColumn(options=list(NOTES_POSSIBLES), required=True, width="small"),
            "Proposé": st.column_config.TextColumn(width="small"),
            "Justification de la proposition": st.column_config.TextColumn(width="large")})
    st.caption("Double-clique sur une case « Probabilité » ou « Impact » pour la modifier.")

    nouvelles = {}
    for r, (_, ligne) in zip(ev, modifie.iterrows()):
        p, i = int(ligne["Probabilité"]), int(ligne["Impact"])
        if (p, i) != (r["probabilite_ia"], r["impact_ia"]):
            nouvelles[r["id"]] = (p, i)
    if nouvelles != etat.notes():
        etat.enregistrer_notes(nouvelles)
        st.rerun()


# --- Questions au document -------------------------------------------------------------------------

def page_questions():
    a = etat.analyse()
    ui.entete("Questions au document", "La réponse est toujours un passage exact du document, avec sa page.",
              puces_contexte())
    if a.get("pages"):
        passages = decouper_passages(a["pages"])
        portee = f"Recherche dans le texte complet des pages {a['contexte']['pages']} ({len(passages)} passages)."
    else:
        passages = [{"page": r["page"], "texte": f"{r['titre']}. {r['extrait']} {r['description']}"}
                    for r in etat.retenus()]
        portee = ("Pour un exemple ou une sauvegarde, la recherche porte sur les risques identifiés. "
                  "Importe le PDF pour chercher dans tout le texte.")
    suggestion = st.pills("Idées de questions", ["risque climatique", "cyberattaque", "taux d'intérêt",
                                                  "liquidité", "réglementation", "notation"])
    question = st.text_input("Ta question", value=suggestion or "",
                             placeholder="ex. Quelle est l'exposition au risque de change ?")
    st.caption(portee)
    if not question:
        return
    resultats = Index(passages).chercher(question, nombre=5)
    if not resultats:
        st.warning("Aucun passage trouvé. Essaie d'autres mots (ex. « taux » plutôt que « rendement »).")
    for n, res in enumerate(resultats, start=1):
        with st.container(border=True):
            st.markdown(f'<span class="puce info">Page {res["page"]}</span> <span class="puce">Résultat {n} · '
                        f'pertinence {res["score"]}</span>', unsafe_allow_html=True)
            st.markdown(surligner(res["texte"], res["termes"]))


# --- Veille & signaux faibles -------------------------------------------------------------------------

def page_veille():
    a, ev = etat.analyse(), etat.evalues()
    ui.entete("Veille & signaux faibles", "Actualité récente (Google Actualités), classée par thème de risque et "
              "reliée aux risques du rapport.", puces_contexte())
    c1, c2 = st.columns([4, 1], vertical_alignment="bottom")
    requete = c1.text_input("Sujet de la veille", value=a["contexte"]["entite"])
    if c2.button("Lancer la veille", type="primary", width="stretch", icon=":material/travel_explore:"):
        st.session_state["veille"] = requete
    if not st.session_state.get("veille"):
        st.info("Lance la veille pour lire l'actualité récente (connexion internet requise, gratuit).")
        return
    try:
        with st.spinner("Lecture de l'actualité…"):
            articles = actualites(st.session_state["veille"])
    except Exception as e:
        st.error(f"Actualité indisponible pour le moment ({e.__class__.__name__}). Réessaie dans quelques minutes.")
        return
    if not articles:
        st.warning("Aucun article trouvé pour cette recherche.")
        return
    signaux = analyser_signaux(articles, ev)
    par_id = {r["id"]: r for r in ev}
    ui.rangee_kpi([("Articles analysés", len(signaux), "actualité récente", ui.BLEU_CLAIR),
                   ("Signaux forts", sum(s["signal"] == "Fort" for s in signaux), "risque déjà élevé",
                    ui.COULEURS["Critique"]),
                   ("Signaux faibles", sum(s["signal"] == "Faible" for s in signaux), "à examiner",
                    ui.COULEURS["Élevée"]),
                   ("Sans thème de risque", sum(s["signal"] == "Neutre" for s in signaux), "actualité générale",
                    "#cfc6b4")])
    st.write("")

    gauche, droite = st.columns([3, 2], gap="large")
    with droite:
        ui.titre_carte("Thèmes détectés")
        themes = pd.Series([t for s in signaux for t in s["themes"]]).value_counts()
        with st.container(border=True):
            if len(themes):
                st.altair_chart(alt.Chart(themes.rename_axis("Thème").reset_index(name="Articles"), height=230)
                                .mark_bar(color=ui.OR_CLAIR, cornerRadiusTopRight=4, cornerRadiusBottomRight=4)
                                .encode(x="Articles:Q", y=alt.Y("Thème:N", sort="-x", title=None))
                                .configure_view(strokeWidth=0), width="stretch")
            else:
                st.caption("Aucun thème de risque dans l'actualité récente.")
            st.caption("🔴 Fort : touche un risque déjà élevé ou critique · 🟠 Faible : sujet de risque peu "
                       "présent ou peu critique dans le rapport, à examiner.")
    with gauche:
        ui.titre_carte("Articles")
        voir_tout = st.toggle("Afficher aussi les articles sans thème de risque")
        icones = {"Fort": "🔴", "Faible": "🟠", "Neutre": "⚪"}
        for s in sorted(signaux, key=lambda s: ["Fort", "Faible", "Neutre"].index(s["signal"])):
            if s["signal"] == "Neutre" and not voir_tout:
                continue
            with st.container(border=True):
                date_txt = s["date"].strftime("%d/%m/%Y") if s["date"] else ""
                st.markdown(f"{icones[s['signal']]} **[{s['titre']}]({s['lien']})**")
                lies = " ".join(f'<span class="puce">{i} · {escape(par_id[i]["titre"][:35])}</span>'
                                for i in s["risques_lies"])
                themes_html = " ".join(f'<span class="puce info">{t}</span>' for t in s["themes"])
                st.markdown(f'<small>{escape(s["source"])} · {date_txt}</small><br>{themes_html} {lies}',
                            unsafe_allow_html=True)


# --- Comparaison --------------------------------------------------------------------------------------

def page_comparer():
    a = etat.analyse()
    ui.entete("Comparaison", "Profil de risque de deux entreprises côte à côte.")
    candidats = {}
    if not a["cle"].startswith("exemple-"):
        candidats[f"{a['contexte']['entite']} (analyse en cours)"] = etat.evalues()
    for nom in etat.EXEMPLES:
        candidats[nom] = etat.evalues() if a["cle"] == f"exemple-{nom}" else etat.evaluer_exemple(nom)
    noms = list(candidats)
    c1, c2 = st.columns(2)
    gauche = c1.selectbox("Entreprise A", noms, index=0)
    droite = c2.selectbox("Entreprise B", noms, index=min(1, len(noms) - 1))

    colonnes = st.columns(2, gap="large")
    for colonne, nom in zip(colonnes, (gauche, droite)):
        rs = candidats[nom]
        with colonne:
            st.markdown(f"#### {nom}")
            ui.rangee_kpi([("Risques", len(rs), "retenus", ui.BLEU_CLAIR),
                           ("Critiques + élevés", sum(r["niveau"] in ("Critique", "Élevée") for r in rs), "",
                            ui.COULEURS["Critique"]),
                           ("Criticité moyenne", f"{sum(r['score'] for r in rs) / max(1, len(rs)):.1f}", "sur 16",
                            ui.BLEU)])
            st.write("")
            ui.liste_risques(classement(rs)[:5])

    lignes = [{"Entreprise": nom, "Catégorie": ui.LIBELLES[r["categorie"]], "Score": r["score"]}
              for nom in (gauche, droite) for r in candidats[nom]]
    ui.titre_carte("Nombre de risques et criticité moyenne par catégorie")
    comp = pd.DataFrame(lignes)
    g1, g2 = st.columns(2)
    couleurs = alt.Scale(range=[ui.OR, ui.VIOLET])
    with g1, st.container(border=True):
        st.altair_chart(alt.Chart(comp, height=240).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
            x=alt.X("Catégorie:N", title=None, axis=alt.Axis(labelAngle=0)), xOffset="Entreprise:N",
            y=alt.Y("count():Q", title="Risques"), color=alt.Color("Entreprise:N", scale=couleurs,
                                                                     legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["Entreprise", "Catégorie", alt.Tooltip("count():Q", title="Risques")]), width="stretch")
    with g2, st.container(border=True):
        st.altair_chart(alt.Chart(comp, height=240).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
            x=alt.X("Catégorie:N", title=None, axis=alt.Axis(labelAngle=0)), xOffset="Entreprise:N",
            y=alt.Y("mean(Score):Q", title="Criticité moyenne", scale=alt.Scale(domain=[0, 16])),
            color=alt.Color("Entreprise:N", scale=couleurs, legend=alt.Legend(orient="bottom", title=None)),
            tooltip=["Entreprise", "Catégorie", alt.Tooltip("mean(Score):Q", format=".1f")]), width="stretch")
    st.caption("À lire avec prudence : chaque entreprise découpe ses risques à sa façon, et une banque et un "
               "assureur n'ont pas les mêmes métiers.")


# --- Rapports & exports ------------------------------------------------------------------------------

def page_rapports():
    a, ev = etat.analyse(), etat.evalues()
    ctx, infos = a["contexte"], a["infos"]
    ui.entete("Rapports & exports", "Les exports reprennent l'état actuel de l'analyse, y compris tes notes ajustées.",
              puces_contexte())
    c1, c2 = st.columns(2)
    entite = c1.text_input("Entreprise (page de garde)", value=ctx["entite"])
    analyste = c2.text_input("Analyste (facultatif)", placeholder="ton nom")
    contexte = {"entite": entite, "analyste": analyste, "document": ctx["document"], "pages": ctx["pages"],
                "modele": infos.get("modele", MOTEUR), "date": date.today().strftime("%d/%m/%Y")}
    base = f"{nom_fichier(entite)}_{date.today().isoformat()}"
    empreinte = (a["cle"], entite, analyste, tuple((r["id"], r["probabilite"], r["impact"]) for r in ev))

    colonnes = st.columns(3, gap="medium")
    with colonnes[0], st.container(border=True):
        st.markdown("#### 📄 Rapport PDF")
        st.caption("Synthèse, méthodologie, matrice, classement et fiches avec extraits vérifiés.")
        synthese_ia = cle_ia_disponible() and st.toggle("Synthèse rédigée par l'IA (payant)")
        if st.button("Générer le rapport", type="primary", width="stretch"):
            with st.spinner("Préparation du rapport…"):
                if synthese_ia:
                    from synthese import rediger_synthese
                    synthese, _ = rediger_synthese(ev, contexte)
                else:
                    synthese, _ = rediger_synthese_gratuite(ev, contexte)
                st.session_state["rapport"] = (empreinte, generer_rapport_pdf(ev, etat.ecartes(), synthese, contexte))
        rapport = st.session_state.get("rapport")
        if rapport and rapport[0] == empreinte:
            st.download_button("⬇️ Télécharger le PDF", rapport[1], f"rapport_risques_{base}.pdf", "application/pdf",
                               width="stretch")
        elif rapport:
            st.warning("L'analyse a changé depuis : génère à nouveau le rapport.")
    with colonnes[1], st.container(border=True):
        st.markdown("#### 📊 Registre Excel")
        st.caption("Une ligne par risque, avec notes, extraits et justifications : le format des équipes risques.")
        st.download_button("⬇️ Télécharger le registre", registre_excel(ev, etat.ecartes(), contexte),
                           f"registre_risques_{base}.xlsx",
                           "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", width="stretch")
    with colonnes[2], st.container(border=True):
        st.markdown("#### 💾 Sauvegarde")
        st.caption("Garde ton analyse et tes notes pour la rouvrir plus tard (page « Nouvelle analyse »).")
        st.download_button("⬇️ Télécharger la sauvegarde",
                           sauvegarder(dict(a, contexte=dict(ctx, entite=entite)),
                                       {r["id"]: [r["probabilite"], r["impact"]] for r in ev if r["ajuste"]}),
                           f"analyse_{base}.json", "application/json", width="stretch")
    st.info("💡 Le site ne garde rien en mémoire : pense à télécharger la sauvegarde avant de fermer la page.")


# --- Méthode & glossaire -------------------------------------------------------------------------------

def page_methode():
    ui.entete("Méthode & glossaire", "Comment l'outil travaille, et les notions clés de la gestion des risques.")
    etapes = [("1 · Cibler", "Le chapitre « Facteurs de risque » du document d'enregistrement universel, où "
                             "l'entreprise décrit elle-même ses principaux risques."),
              ("2 · Identifier", "Chaque intitulé de risque est repéré, classé (financier, opérationnel, "
                                 "réglementaire) et relié aux référentiels."),
              ("3 · Prouver", "Chaque risque est appuyé par un extrait recherché mot pour mot dans le PDF. "
                              "Pas d'extrait vérifié, pas de risque."),
              ("4 · Évaluer", "Notes de probabilité et d'impact proposées par des règles lisibles, puis validées "
                              "ou ajustées par l'analyste.")]
    colonnes = st.columns(4)
    for colonne, (titre, texte) in zip(colonnes, etapes):
        colonne.markdown(ui.carte(titre, texte), unsafe_allow_html=True)
    st.write("")
    with st.expander("Règles de notation du moteur gratuit", expanded=True):
        st.markdown(
            "Point de départ : **probabilité 2 × impact 2**, car un URD ne présente que des risques jugés "
            "significatifs.\n\n"
            "- **Probabilité** : +1 si le texte évoque un risque déjà matérialisé ou en cours · +1 si le risque est "
            "présenté en premier dans sa rubrique · −1 s'il est peu développé.\n"
            "- **Impact** : +1 si l'intitulé vise au moins 3 dimensions (résultats, solvabilité, liquidité…) · +1 pour "
            "un vocabulaire d'intensité (« significatif », « majeur »…) · +1 si la solvabilité ou la continuité "
            "sont menacées.\n\n"
            "**Criticité = probabilité × impact** : 1-3 faible · 4-6 modérée · 8-9 élevée · 12-16 critique.")
        st.table(pd.DataFrame([{"Niveau": f"{n} · {NIVEAUX[n]}", "Probabilité (1 à 3 ans)": ECHELLE_PROBABILITE[n],
                                "Impact": ECHELLE_IMPACT[n]} for n in NOTES_POSSIBLES]).set_index("Niveau"))
    gauche, droite = st.columns(2, gap="large")
    with gauche:
        ui.titre_carte("Référentiels")
        for nom, texte in REFERENTIELS.items():
            with st.expander(nom):
                st.write(texte)
    with droite:
        ui.titre_carte("Notions clés")
        for nom, texte in NOTIONS.items():
            with st.expander(nom):
                st.write(texte)
    st.caption("⚠️ Outil d'aide à l'analyse : les résultats doivent être validés par un professionnel du risque. "
               "Données publiques uniquement.")
