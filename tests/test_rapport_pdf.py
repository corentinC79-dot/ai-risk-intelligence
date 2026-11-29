"""
Tests automatiques du rapport PDF (gratuits, sans appel à Claude).

Lancer : .venv/bin/python tests/test_rapport_pdf.py
On fabrique un petit jeu de risques fictifs, on génère le PDF, puis on relit
son texte pour vérifier que tout y est (et que les caractères spéciaux passent).
"""

import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pypdf import PdfReader

from criticite import evaluer, numeroter
from rapport_pdf import generer_rapport_pdf, nettoyer


def risque(titre, p, i, p_ia=None, i_ia=None, **autres):
    r = {"titre": titre, "categorie": "financier", "description": f"Description de {titre}.",
         "extrait": f"Extrait cité pour {titre}.", "page": 12, "page_citee": 12,
         "verification": "verifie", "referentiels": ["ISO 31000"],
         "justification_notation": f"Justification de {titre}.", "probabilite": p, "impact": i}
    r.update(autres)
    p_ia, i_ia = p_ia or p, i_ia or i
    return dict(r, probabilite_ia=p_ia, impact_ia=i_ia, ajuste=(p, i) != (p_ia, i_ia))


RISQUES = [evaluer(r) for r in numeroter([
    risque("Risque de liquidité", 4, 4),
    risque("Cyberattaque & fraude <test>", 3, 3, categorie="operationnel"),
    risque("Sanction réglementaire", 2, 3, p_ia=1, i_ia=3, categorie="reglementaire"),
    risque("Risque de change ≈ 5 % 🟥", 1, 1, verification="page_corrigee", page_citee=99),
])]
ECARTES = [{"titre": "Risque inventé", "page_citee": 7, "extrait": "Phrase absente du document."}]
SYNTHESE = {"vue_ensemble": "Vue d'ensemble de test.",
            "risques_prioritaires": [{"id": "R1", "titre": "Risque de liquidité", "commentaire": "Prioritaire."}],
            "points_attention": ["Point d'attention de test."], "ids_inconnus": []}
CONTEXTE = {"entite": "Entité Test", "document": "rapport_test.pdf", "pages": "10 à 20",
            "analyste": "Analyste Test", "modele": "claude-opus-5-5"}


def main():
    pdf = generer_rapport_pdf(RISQUES, ECARTES, SYNTHESE, CONTEXTE)
    texte = " ".join(" ".join(p.extract_text() for p in PdfReader(io.BytesIO(pdf)).pages).split())

    attendus = [
        "Rapport Risk Management", "Entité Test", "Analyste Test", "document à valider",
        "1. Synthèse", "Vue d'ensemble de test.", "R1 — Risque de liquidité", "Point d'attention de test.",
        "2. Méthodologie", "3. Matrice de criticité", "4. Classement", "5. Fiches détaillées",
        "16 — Critique", "9 — Élevée", "6 — Modérée", "1 — Faible",
        "Ajustées (IA : 1 × 3)",                     # note corrigée par l'analyste
        "page indiquée par l'IA : 99",               # page corrigée par la vérification
        "Cyberattaque & fraude <test>",              # & et < affichés tels quels
        "Risque de change ~ 5 %",                    # ≈ remplacé, émoji retiré
        "Annexe — Risques écartés", "Risque inventé",
    ]
    echecs = [a for a in attendus if a not in texte]
    for a in attendus:
        print(f"{'ÉCHEC' if a in echecs else 'OK   '} {a}")

    ok_nettoyer = nettoyer("a 🟥 b ≥ c & d") == "a  b &gt;= c &amp; d"
    print(f"{'OK   ' if ok_nettoyer else 'ÉCHEC'} nettoyage des caractères spéciaux")

    total = len(attendus) + 1
    reussis = total - len(echecs) - (not ok_nettoyer)
    print(f"\n{reussis}/{total} tests réussis")
    sys.exit(0 if reussis == total else 1)


if __name__ == "__main__":
    main()
