"""
Tests automatiques de la vérification des extraits (sans appel à Claude, gratuit).

Lancer : .venv/bin/python tests/test_verification.py
Chaque cas imite une situation réelle : bonne citation, mauvaise page,
citation inventée, mise en page du PDF, points de suspension…
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from verification import INTROUVABLE, PAGE_CORRIGEE, VERIFIE, verifier_extraits

PAGES = [
    {"page": 10, "texte": "Le Groupe est exposé au risque de liquidité en cas de\n"
                          "tensions  sur les marchés financiers."},
    {"page": 11, "texte": "Une cyberattaque pourrait interrompre les systèmes de paie-\n"
                          "ment du Groupe. Les prestataires TIC sont suivis selon DORA."},
    {"page": 12, "texte": "L’évolution de la réglementation Solvabilité II pourrait "
                          "accroître les exigences de capital. Le Groupe suit ces travaux "
                          "avec attention et adapte sa gestion du capital."},
]


def risque(extrait, page):
    return {"titre": "t", "categorie": "financier", "description": "d",
            "extrait": extrait, "page": page, "referentiels": []}


CAS = [
    # (description du cas, extrait, page citée, résultat attendu, page attendue)
    ("citation exacte, espaces et retour à la ligne différents",
     "Le Groupe est exposé au risque de liquidité en cas de tensions sur les marchés financiers.",
     10, VERIFIE, 10),
    ("mot coupé en fin de ligne dans le PDF (paie-\\nment)",
     "Une cyberattaque pourrait interrompre les systèmes de paiement du Groupe.",
     11, VERIFIE, 11),
    ("apostrophe différente (’ dans le PDF, ' chez Claude) et majuscules",
     "l'évolution de la réglementation Solvabilité II pourrait accroître les exigences de capital.",
     12, VERIFIE, 12),
    ("bonne citation mais mauvaise page -> page corrigée",
     "Les prestataires TIC sont suivis selon DORA.",
     10, PAGE_CORRIGEE, 11),
    ("citation avec points de suspension […]",
     "L’évolution de la réglementation Solvabilité II pourrait […] adapte sa gestion du capital.",
     12, VERIFIE, 12),
    ("citation inventée",
     "Le Groupe anticipe une forte hausse du risque de crédit sur ses obligations souveraines.",
     10, INTROUVABLE, 10),
    ("citation légèrement reformulée (un mot changé) -> refusée",
     "Le Groupe est exposé au risque de solvabilité en cas de tensions sur les marchés financiers.",
     10, INTROUVABLE, 10),
    ("citation trop courte pour prouver quoi que ce soit",
     "Le Groupe",
     10, INTROUVABLE, 10),
]


def main():
    echecs = 0
    for description, extrait, page, attendu, page_attendue in CAS:
        r = verifier_extraits([risque(extrait, page)], PAGES)[0]
        ok = r["verification"] == attendu and r["page"] == page_attendue
        echecs += not ok
        print(f"{'OK   ' if ok else 'ÉCHEC'} {description} -> {r['verification']} (page {r['page']})")
    print(f"\n{len(CAS) - echecs}/{len(CAS)} tests réussis")
    sys.exit(1 if echecs else 0)


if __name__ == "__main__":
    main()
