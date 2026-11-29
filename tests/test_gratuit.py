"""
Tests automatiques de la version gratuite (sans IA, sans internet, sans les PDF réels).

Lancer : .venv/bin/python tests/test_gratuit.py
On fabrique un petit « document d'enregistrement universel » fictif en PDF, avec
des intitulés de risques en gras, puis on vérifie le moteur de règles, la
synthèse automatique, la recherche, les signaux faibles et les exports.
"""

import io
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate

from criticite import evaluer, numeroter
from exports import ouvrir, registre_excel, sauvegarder
from lecture_pdf import extraire_pages
from moteur_regles import analyser_risques_gratuit
from recherche import Index, decouper_passages
from signaux import analyser_signaux
from synthese_regles import rediger_synthese_gratuite
from verification import verifier_extraits

resultats = []


def verifier(description, condition):
    resultats.append(bool(condition))
    print(f"{'OK   ' if condition else 'ÉCHEC'} {description}")


def faux_rapport():
    gras = ParagraphStyle("g", fontName="Helvetica-Bold", fontSize=10, leading=13)
    normal = ParagraphStyle("n", fontName="Helvetica", fontSize=10, leading=13)
    corps = ("Ce risque a déjà eu des effets au cours de l'exercice et continue de peser. "
             "Les conséquences pourraient être significatives pour le Groupe. ") * 4
    contenu = [
        Paragraph("1.1 Risques de marché", gras),
        Paragraph("Des variations des taux d'intérêt pourraient avoir un effet défavorable significatif "
                  "sur nos activités, nos résultats et notre solvabilité", gras),
        Paragraph(corps, normal),
        Paragraph("Les fluctuations des taux de change pourraient affecter nos résultats", gras),
        Paragraph("Le Groupe gère ce risque par des couvertures adaptées.", normal),
        PageBreak(),
        Paragraph("1.2 Risques opérationnels", gras),
        Paragraph("Des cyberattaques visant nos systèmes d'information pourraient perturber nos activités", gras),
        Paragraph("Les attaques informatiques et la défaillance de prestataires de services TIC sont "
                  "suivies dans le cadre de la résilience opérationnelle. " * 3, normal),
        Paragraph("1.3 Risques réglementaires", gras),
        Paragraph("Des sanctions des autorités de supervision pourraient nuire à notre réputation", gras),
        Paragraph("Le Groupe est soumis à la réglementation prudentielle et aux contrôles de conformité. " * 3, normal),
    ]
    tampon = io.BytesIO()
    SimpleDocTemplate(tampon, pagesize=A4).build(contenu)
    return tampon.getvalue()


# 1. Moteur de règles
pdf = faux_rapport()
pages = extraire_pages(io.BytesIO(pdf))
risques, infos = analyser_risques_gratuit(pdf, 1, len(pages), pages)
risques = verifier_extraits(risques, pages)
titres = [r["titre"] for r in risques]
verifier("4 facteurs de risque détectés (titres de rubrique ignorés)", len(risques) == 4)
verifier("titre court = sujet de la phrase", "Des variations des taux d'intérêt" in titres)
verifier("tous les extraits vérifiés dans le PDF", all(r["verification"] == "verifie" for r in risques))
categories = {r["titre"][:20]: r["categorie"] for r in risques}
verifier("taux d'intérêt -> financier", categories["Des variations des t"] == "financier")
verifier("cyberattaques -> opérationnel", categories["Des cyberattaques vi"] == "operationnel")
verifier("sanctions -> réglementaire", categories["Des sanctions des au"] == "reglementaire")
cyber = next(r for r in risques if r["titre"].startswith("Des cyberattaques"))
verifier("DORA cité pour le risque cyber", "DORA" in cyber["referentiels"])
taux = risques[0]
verifier("risque déjà matérialisé + présenté en premier -> probabilité ≥ 3", taux["probabilite"] >= 3)
verifier("intensité + 3 dimensions -> impact ≥ 3", taux["impact"] >= 3)
verifier("justification lisible", taux["justification_notation"].startswith("Probabilité"))
verifier("même document = même résultat (déterministe)",
         analyser_risques_gratuit(pdf, 1, len(pages), pages)[0][0]["probabilite"] == taux["probabilite"])
verifier("coût nul", infos["cout_estime_dollars"] == 0)

# 2. Synthèse automatique
evalues = [evaluer(dict(r, probabilite_ia=r["probabilite"], impact_ia=r["impact"], ajuste=False))
           for r in numeroter(risques)]
synthese, _ = rediger_synthese_gratuite(evalues, {"document": "doc test", "pages": "1 à 2"})
verifier("synthèse : chiffres exacts", "4 risques" in synthese["vue_ensemble"])
verifier("synthèse : risques prioritaires existants",
         all(p["id"] in {r["id"] for r in evalues} for p in synthese["risques_prioritaires"]))

# 3. Recherche dans le document
index = Index(decouper_passages(pages))
trouve = index.chercher("cyberattaque informatique")
verifier("recherche : le passage cyber arrive en tête", trouve and "attaques informatiques" in trouve[0]["texte"])
verifier("recherche : aucune réponse inventée", index.chercher("zzzz inexistant") == [])

# 4. Signaux faibles (articles fictifs, sans internet)
articles = [{"titre": "Cyberattaque massive : les systèmes d'information du groupe perturbés", "lien": "",
             "source": "Test", "date": datetime.now(timezone.utc)},
            {"titre": "Le groupe sponsorise un tournoi de tennis", "lien": "", "source": "Test", "date": None}]
signaux = analyser_signaux(articles, evalues)
verifier("signal : article cyber relié à un thème de risque", "Cybersécurité" in signaux[0]["themes"])
verifier("signal : article sans rapport = neutre", signaux[1]["signal"] == "Neutre")

# 5. Exports
excel = registre_excel(evalues, [], {"entite": "Test"})
verifier("export Excel produit un fichier .xlsx", excel[:2] == b"PK")
analyse = {"contexte": {"entite": "Test"}, "infos": infos, "risques": risques}
rouverte, notes = ouvrir(sauvegarder(analyse, {"R1": [4, 4]}))
verifier("sauvegarde puis réouverture : identique", rouverte["risques"] == risques and notes == {"R1": (4, 4)})
try:
    ouvrir(b"pas du json")
    verifier("fichier invalide refusé", False)
except ValueError:
    verifier("fichier invalide refusé", True)

print(f"\n{sum(resultats)}/{len(resultats)} tests réussis")
sys.exit(0 if all(resultats) else 1)
