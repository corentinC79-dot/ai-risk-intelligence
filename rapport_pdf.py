"""
V3 — Création du rapport Risk Management au format PDF (bibliothèque reportlab).

Le rapport reprend l'état de l'appli au moment de l'export : risques retenus,
notes finales (y compris les corrections de l'analyste), synthèse de l'IA,
risques écartés. Aucun appel à Claude ici : la mise en page est gratuite.

Police : Helvetica, intégrée à tous les lecteurs PDF (aucun fichier à fournir).
Elle ne sait pas afficher certains caractères (émojis, ≈, ≥…) : la fonction
`nettoyer` les remplace avant l'écriture.
"""

import io
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer,
                                Table, TableStyle)

from criticite import NIVEAUX_CRITICITE, NOTES_POSSIBLES, classement, matrice, niveau, score
from prompts import ECHELLE_IMPACT, ECHELLE_PROBABILITE, NIVEAUX, REFERENTIELS

# --- Couleurs et styles --------------------------------------------------------
BLEU = colors.HexColor("#1f3a5f")
GRIS = colors.HexColor("#5f6b7a")
GRIS_CLAIR = colors.HexColor("#eef1f5")
JAUNE_ALERTE = colors.HexColor("#fff4ce")
COULEURS_NIVEAU = {nom: colors.HexColor(c) for _, nom, _, c in NIVEAUX_CRITICITE}
CATEGORIES = {"financier": "Financier", "operationnel": "Opérationnel", "reglementaire": "Réglementaire"}

_base = getSampleStyleSheet()
STYLES = {
    "titre": ParagraphStyle("titre", parent=_base["Title"], fontName="Helvetica-Bold",
                            fontSize=26, leading=32, textColor=BLEU, alignment=0),
    "soustitre": ParagraphStyle("soustitre", parent=_base["Normal"], fontSize=15, leading=20,
                                textColor=GRIS),
    "h1": ParagraphStyle("h1", parent=_base["Heading1"], fontName="Helvetica-Bold", fontSize=16,
                         leading=20, textColor=BLEU, spaceBefore=6, spaceAfter=10),
    "h2": ParagraphStyle("h2", parent=_base["Heading2"], fontName="Helvetica-Bold", fontSize=12,
                         leading=15, textColor=BLEU, spaceBefore=10, spaceAfter=4),
    "texte": ParagraphStyle("texte", parent=_base["Normal"], fontName="Helvetica", fontSize=9.5,
                            leading=13.5, spaceAfter=6),
    "petit": ParagraphStyle("petit", parent=_base["Normal"], fontName="Helvetica", fontSize=8,
                            leading=10.5, textColor=GRIS),
    "cellule": ParagraphStyle("cellule", parent=_base["Normal"], fontName="Helvetica", fontSize=8,
                              leading=10),
    "cellule_gras": ParagraphStyle("cellule_gras", parent=_base["Normal"], fontName="Helvetica-Bold",
                                   fontSize=8, leading=10),
    "entete": ParagraphStyle("entete", parent=_base["Normal"], fontName="Helvetica-Bold",
                             fontSize=8, leading=10, textColor=colors.white),
    "case": ParagraphStyle("case", parent=_base["Normal"], fontName="Helvetica-Bold", fontSize=8.5,
                           leading=11, alignment=TA_CENTER),
    "citation": ParagraphStyle("citation", parent=_base["Normal"], fontName="Helvetica-Oblique",
                               fontSize=9, leading=12.5, textColor=colors.HexColor("#333333")),
    "puce": ParagraphStyle("puce", parent=_base["Normal"], fontName="Helvetica", fontSize=9.5,
                           leading=13.5, leftIndent=12, bulletIndent=2, spaceAfter=4),
}

# Caractères que Helvetica ne sait pas afficher -> équivalent lisible.
REMPLACEMENTS = {"≈": "~", "≥": ">=", "≤": "<=", "→": "->", "←": "<-", " ": " ",
                 " ": " ", "‑": "-", "‐": "-", "✓": "OK", "✗": "X"}


def nettoyer(texte):
    """Rend un texte affichable en Helvetica et sûr pour la mise en forme reportlab."""
    texte = "".join(REMPLACEMENTS.get(c, c) for c in str(texte))
    # On ne garde que les caractères que l'encodage de Helvetica (cp1252) connaît.
    texte = texte.encode("cp1252", errors="ignore").decode("cp1252")
    return escape(texte)  # & < > deviennent du texte, pas de la mise en forme


def P(texte, style="texte"):
    """Raccourci : un paragraphe à partir d'un texte brut (nettoyé)."""
    return Paragraph(nettoyer(texte), STYLES[style])


def PM(texte_avec_balises, style="texte"):
    """Paragraphe dont le texte contient déjà des balises (<b>…), parties variables nettoyées."""
    return Paragraph(texte_avec_balises, STYLES[style])


def encadre(contenu, fond=GRIS_CLAIR, bordure=None):
    """Met une liste d'éléments dans un cadre coloré."""
    t = Table([[contenu]], colWidths=[17 * cm])
    style = [("BACKGROUND", (0, 0), (-1, -1), fond),
             ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
             ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8)]
    if bordure:
        style.append(("BOX", (0, 0), (-1, -1), 0.8, bordure))
    t.setStyle(TableStyle(style))
    return t


def tableau(lignes, largeurs, entete=True, styles_en_plus=()):
    """Tableau standard : en-tête bleu, lignes alternées."""
    t = Table(lignes, colWidths=largeurs, repeatRows=1 if entete else 0)
    style = [("FONTNAME", (0, 0), (-1, -1), "Helvetica"), ("FONTSIZE", (0, 0), (-1, -1), 8),
             ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("GRID", (0, 0), (-1, -1), 0.4, colors.white),
             ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
    if entete:
        style += [("BACKGROUND", (0, 0), (-1, 0), BLEU), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                  ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]
        style += [("BACKGROUND", (0, i), (-1, i), GRIS_CLAIR) for i in range(2, len(lignes), 2)]
    t.setStyle(TableStyle(style + list(styles_en_plus)))
    return t


# --- Les parties du rapport ------------------------------------------------------

def page_de_garde(contexte):
    infos = [
        ["Entité analysée", contexte["entite"]],
        ["Document source", contexte["document"]],
        ["Pages analysées", contexte["pages"]],
        ["Date du rapport", contexte.get("date") or date.today().strftime("%d/%m/%Y")],
        ["Analyste", contexte.get("analyste") or "Non renseigné"],
        ["Modèle d'IA", contexte.get("modele", "Claude")],
    ]
    lignes = [[P(a, "cellule_gras"), P(b, "cellule")] for a, b in infos]
    t = Table(lignes, colWidths=[4.5 * cm, 12.5 * cm])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.lightgrey),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    avertissement = encadre([
        PM("<b>Outil d'aide à l'analyse — document à valider</b>", "texte"),
        P("Ce rapport a été produit avec l'assistance d'une intelligence artificielle, à partir "
          "de documents publics uniquement. Chaque risque est justifié par un extrait du document "
          "source, vérifié automatiquement. Les notes de probabilité et d'impact et la synthèse "
          "sont des propositions : elles doivent être relues et validées par un professionnel "
          "de la gestion des risques avant toute utilisation.", "texte"),
    ], fond=JAUNE_ALERTE, bordure=colors.HexColor("#e0b500"))
    return [Spacer(1, 3 * cm), P("Rapport Risk Management", "titre"), Spacer(1, 4),
            P(contexte["entite"], "soustitre"), Spacer(1, 1.5 * cm), t, Spacer(1, 1.5 * cm),
            avertissement, PageBreak()]


def chiffres_cles(risques):
    noms = ["Critique", "Élevée", "Modérée", "Faible"]
    entete = ["Risques retenus"] + noms + ["Notes ajustées"]
    valeurs = ([str(len(risques))] + [str(sum(r["niveau"] == n for r in risques)) for n in noms]
               + [f"{sum(r['ajuste'] for r in risques)}/{len(risques)}"])
    t = Table([[P(e, "case") for e in entete], [P(v, "case") for v in valeurs]],
              colWidths=[17 * cm / 6] * 6)
    style = [("BACKGROUND", (0, 0), (-1, 0), GRIS_CLAIR), ("FONTSIZE", (0, 1), (-1, 1), 14),
             ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
             ("GRID", (0, 0), (-1, -1), 0.8, colors.white)]
    style += [("BACKGROUND", (i, 1), (i, 1), COULEURS_NIVEAU[n]) for i, n in enumerate(noms, start=1)]
    t.setStyle(TableStyle(style))
    return t


def partie_synthese(synthese, risques):
    elements = [P("1. Synthèse", "h1"),
                encadre([P("Projet rédigé par l'IA à partir des seuls risques retenus et de leurs "
                           "notes finales. À relire et valider par l'analyste.", "petit")]),
                Spacer(1, 8), chiffres_cles(risques), Spacer(1, 10),
                P("Vue d'ensemble", "h2"), P(synthese["vue_ensemble"])]
    if synthese["risques_prioritaires"]:
        elements.append(P("Risques prioritaires", "h2"))
        for item in synthese["risques_prioritaires"]:
            elements.append(PM(f"<b>{nettoyer(item['id'])} — {nettoyer(item['titre'])}.</b> "
                               f"{nettoyer(item['commentaire'])}", "puce"))
    if synthese["points_attention"]:
        elements.append(P("Points d'attention", "h2"))
        for point in synthese["points_attention"]:
            elements.append(Paragraph(nettoyer(point), STYLES["puce"], bulletText="•"))
    elements.append(PageBreak())
    return elements


def partie_methodologie(contexte):
    texte = [
        f"<b>Source.</b> {nettoyer(contexte['document'])}, pages {nettoyer(contexte['pages'])}. "
        "L'analyse cible le chapitre « Facteurs de risque », où l'entité décrit elle-même ses "
        "principaux risques. Seules des données publiques sont utilisées.",
        "<b>Identification.</b> Un modèle d'IA (" + nettoyer(contexte.get("modele", "Claude")) + ") "
        "identifie les risques financiers, opérationnels et réglementaires. Règle de preuve : "
        "chaque risque doit être appuyé par un extrait copié mot pour mot du document, avec son "
        "numéro de page, sans connaissance extérieure.",
        "<b>Vérification automatique.</b> Chaque extrait est recherché dans le texte du PDF "
        "(comparaison insensible à la mise en page : espaces, retours à la ligne, apostrophes, "
        "mots coupés). Extrait retrouvé : risque retenu (page corrigée si nécessaire). Extrait "
        "introuvable : risque écarté et listé en annexe.",
        "<b>Notation.</b> L'IA propose une note de probabilité (horizon 1 à 3 ans) et d'impact de 1 à 4, "
        "justifiée par des éléments du document (ordre de présentation, montants, vocabulaire, "
        "événements survenus). L'analyste peut corriger chaque note ; le rapport indique les notes "
        "ajustées. Criticité = probabilité × impact.",
        "<b>Référentiels.</b> " + nettoyer(", ".join(REFERENTIELS)) + ". Un référentiel prudentiel "
        "n'est cité que s'il concerne le type d'entité (Bâle III : banques ; Solvabilité II : assureurs).",
    ]
    elements = [P("2. Méthodologie", "h1")] + [PM(t) for t in texte]
    lignes = [[P("Niveau", "entete"), P("Probabilité", "entete"), P("Impact", "entete")]]
    lignes += [[P(f"{n} — {NIVEAUX[n]}", "cellule"), P(ECHELLE_PROBABILITE[n], "cellule"),
                P(ECHELLE_IMPACT[n], "cellule")] for n in NOTES_POSSIBLES]
    t = tableau(lignes, [3 * cm, 6 * cm, 8 * cm])
    elements += [P("Échelles de notation", "h2"), t, Spacer(1, 6),
                 P("Niveaux de criticité : 1 à 3 faible · 4 à 6 modérée · 8 et 9 élevée · "
                   "12 à 16 critique.", "petit"), PageBreak()]
    return elements


def partie_matrice(risques):
    cases = matrice(risques)
    lignes = []
    styles = [("GRID", (1, 0), (-1, 3), 1.5, colors.white), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
              ("ALIGN", (0, 0), (-1, -1), "CENTER")]
    for ligne, p in enumerate((4, 3, 2, 1)):
        rangee = [P(f"P{p} — {NIVEAUX[p]}", "cellule_gras")]
        for colonne, i in enumerate(NOTES_POSSIBLES, start=1):
            rangee.append(P(" ".join(cases[(p, i)]), "case"))
            styles.append(("BACKGROUND", (colonne, ligne), (colonne, ligne),
                           COULEURS_NIVEAU[niveau(score(p, i))[0]]))
        lignes.append(rangee)
    lignes.append([""] + [P(f"I{i} — {NIVEAUX[i]}", "cellule_gras") for i in NOTES_POSSIBLES])
    t = Table(lignes, colWidths=[3 * cm] + [3.5 * cm] * 4, rowHeights=[2.2 * cm] * 4 + [0.8 * cm])
    t.setStyle(TableStyle(styles))
    return [P("3. Matrice de criticité", "h1"),
            P("Lignes : probabilité (P), de bas en haut. Colonnes : impact (I), de gauche à droite. "
              "Les numéros renvoient au classement et aux fiches détaillées.", "petit"),
            Spacer(1, 8), t, Spacer(1, 16)]


def partie_classement(risques):
    entete = ["Rang", "N°", "Risque", "Catégorie", "P × I", "Criticité", "Notes"]
    lignes = [[P(e, "entete") for e in entete]]
    styles = []
    for rang, r in enumerate(classement(risques), start=1):
        notes = (f"Ajustées (IA : {r['probabilite_ia']} × {r['impact_ia']})" if r["ajuste"] else "IA")
        lignes.append([P(str(rang), "cellule"), P(r["id"], "cellule_gras"), P(r["titre"], "cellule"),
                       P(CATEGORIES[r["categorie"]], "cellule"),
                       P(f"{r['probabilite']} × {r['impact']}", "cellule"),
                       P(f"{r['score']} — {r['niveau']}", "cellule_gras"), P(notes, "cellule")])
        styles.append(("BACKGROUND", (5, rang), (5, rang), COULEURS_NIVEAU[r["niveau"]]))
    t = tableau(lignes, [1.3 * cm, 1.1 * cm, 5.9 * cm, 2.3 * cm, 1.4 * cm, 2.3 * cm, 2.7 * cm],
                styles_en_plus=styles)
    return [P("4. Classement des risques par criticité", "h1"), t,
            Spacer(1, 4), P("À score égal, le risque dont l'impact est le plus fort est classé devant.",
                            "petit"), PageBreak()]


def fiche(r):
    couleur = COULEURS_NIVEAU[r["niveau"]]
    bandeau = Table([[P(f"{r['id']} — {r['titre']}", "cellule_gras"),
                      P(f"{r['score']} — {r['niveau']}", "case")]],
                    colWidths=[13.5 * cm, 3.5 * cm])
    bandeau.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), GRIS_CLAIR),
                                 ("BACKGROUND", (1, 0), (1, 0), couleur),
                                 ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                                 ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
    verification = ("extrait vérifié dans le PDF" if r["verification"] == "verifie"
                    else f"extrait vérifié, page corrigée (page indiquée par l'IA : {r['page_citee']})")
    notation = f"Probabilité {r['probabilite']} × Impact {r['impact']}"
    if r["ajuste"]:
        notation += f" — ajustée par l'analyste (proposition IA : {r['probabilite_ia']} × {r['impact_ia']})"
    else:
        notation += " — proposée par l'IA"
    citation = encadre([P(f"« {r['extrait']} »", "citation"),
                        P(f"Page {r['page']} — {verification}", "petit")])
    return KeepTogether([
        bandeau, Spacer(1, 4),
        PM(f"<b>Catégorie :</b> {nettoyer(CATEGORIES[r['categorie']])} &nbsp;&nbsp; "
           f"<b>Référentiels :</b> {nettoyer(', '.join(r['referentiels']) or 'aucun')}"),
        P(r["description"]), citation, Spacer(1, 4),
        PM(f"<b>Notation :</b> {nettoyer(notation)}"),
        PM(f"<b>Justification :</b> {nettoyer(r['justification_notation'])}"),
        Spacer(1, 12)])


def partie_fiches(risques):
    return [P("5. Fiches détaillées", "h1")] + [fiche(r) for r in classement(risques)]


def partie_annexes(ecartes):
    elements = [PageBreak(), P("Annexe — Risques écartés", "h1"),
                P("Risques proposés par l'IA dont l'extrait n'a pas été retrouvé mot pour mot dans "
                  "les pages analysées. Conformément à la règle de preuve, ils ne sont pas retenus.",
                  "petit"), Spacer(1, 6)]
    if not ecartes:
        elements.append(P("Aucun : tous les extraits proposés ont été retrouvés dans le document."))
    for r in ecartes:
        elements += [PM(f"<b>{nettoyer(r['titre'])}</b> (page indiquée : {nettoyer(r['page_citee'])})"),
                     encadre([P(f"« {r['extrait']} »", "citation")]), Spacer(1, 6)]
    return elements


# --- Assemblage ------------------------------------------------------------------

def generer_rapport_pdf(risques, ecartes, synthese, contexte):
    """
    Construit le rapport et renvoie le PDF sous forme d'octets (prêt à télécharger).

    risques  : risques retenus, numérotés et évalués (avec probabilite_ia, impact_ia, ajuste)
    ecartes  : risques écartés (extrait introuvable)
    synthese : résultat de synthese.rediger_synthese
    contexte : {"entite", "document", "pages", "analyste", "modele", "date"}
    """
    tampon = io.BytesIO()
    entite = nettoyer(contexte["entite"])

    def pied_de_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(GRIS)
        canvas.drawString(2 * cm, 1.2 * cm, f"Rapport Risk Management — {entite} — "
                                            "Projet assisté par IA, à valider par un professionnel")
        canvas.drawRightString(A4[0] - 2 * cm, 1.2 * cm, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(tampon, pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                            topMargin=2 * cm, bottomMargin=2 * cm,
                            title=f"Rapport Risk Management — {contexte['entite']}",
                            author="AI Risk Intelligence")
    elements = (page_de_garde(contexte) + partie_synthese(synthese, risques)
                + partie_methodologie(contexte) + partie_matrice(risques)
                + partie_classement(risques) + partie_fiches(risques) + partie_annexes(ecartes))
    doc.build(elements, onFirstPage=lambda c, d: None, onLaterPages=pied_de_page)
    return tampon.getvalue()
