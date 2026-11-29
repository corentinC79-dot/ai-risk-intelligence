"""
Tests automatiques du calcul de criticité (gratuits, sans appel à Claude).

Lancer : .venv/bin/python tests/test_criticite.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from criticite import classement, evaluer, matrice, niveau, numeroter, score

resultats = []


def verifier(description, obtenu, attendu):
    ok = obtenu == attendu
    resultats.append(ok)
    print(f"{'OK   ' if ok else 'ÉCHEC'} {description} -> {obtenu}" + ("" if ok else f" (attendu {attendu})"))


def leve_erreur(fonction, *args):
    try:
        fonction(*args)
        return False
    except ValueError:
        return True


# 1. Score = probabilité × impact
verifier("score 1 × 1", score(1, 1), 1)
verifier("score 3 × 4", score(3, 4), 12)
verifier("score 4 × 4", score(4, 4), 16)
verifier("note 5 refusée", leve_erreur(score, 5, 2), True)
verifier("note 0 refusée", leve_erreur(score, 2, 0), True)

# 2. Seuils des niveaux (les valeurs limites sont les plus importantes à tester)
for s, attendu in [(1, "Faible"), (3, "Faible"), (4, "Modérée"), (6, "Modérée"),
                   (8, "Élevée"), (9, "Élevée"), (12, "Critique"), (16, "Critique")]:
    verifier(f"score {s:2d} -> niveau", niveau(s)[0], attendu)

# 3. Toutes les cases de la grille 4×4 ont un niveau (aucun trou)
tous = {niveau(score(p, i))[0] for p in range(1, 5) for i in range(1, 5)}
verifier("les 4 niveaux existent dans la grille", sorted(tous), sorted(["Faible", "Modérée", "Élevée", "Critique"]))

# 4. Numérotation, matrice et classement sur un petit exemple
exemple = [
    {"titre": "A", "probabilite": 2, "impact": 2},   # 4  Modérée
    {"titre": "B", "probabilite": 4, "impact": 3},   # 12 Critique
    {"titre": "C", "probabilite": 3, "impact": 2},   # 6  Modérée
    {"titre": "D", "probabilite": 2, "impact": 3},   # 6  Modérée, impact plus fort que C
    {"titre": "E", "probabilite": 2, "impact": 2},   # 4  même case que A
]
risques = [evaluer(r) for r in numeroter(exemple)]
verifier("identifiants", [r["id"] for r in risques], ["R1", "R2", "R3", "R4", "R5"])
verifier("niveau de B", risques[1]["niveau"], "Critique")

cases = matrice(risques)
verifier("la matrice a 16 cases", len(cases), 16)
verifier("deux risques dans la case P2 × I2", cases[(2, 2)], ["R1", "R5"])
verifier("case vide P1 × I1", cases[(1, 1)], [])

ordre = [r["titre"] for r in classement(risques)]
verifier("classement (à score égal, l'impact fort passe devant)", ordre, ["B", "D", "C", "A", "E"])

print(f"\n{sum(resultats)}/{len(resultats)} tests réussis")
sys.exit(0 if all(resultats) else 1)
