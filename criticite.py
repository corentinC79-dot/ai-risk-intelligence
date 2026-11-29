"""
V2 — Calcul de la criticité et construction de la matrice probabilité × impact.

Ce fichier ne fait que des calculs simples, sans appel à Claude (donc gratuit).
Les notes de probabilité et d'impact vont de 1 à 4 (voir prompts.py).

Criticité = probabilité × impact, soit un score de 1 à 16, rangé en 4 niveaux :
   1 à 3   -> Faible   (vert)
   4 à 6   -> Modérée  (jaune)
   8 et 9  -> Élevée   (orange)
   12 à 16 -> Critique (rouge)
(7, 10, 11, 13, 14 et 15 ne peuvent pas sortir d'un produit de deux notes de 1 à 4.)
"""

# Chaque niveau : (score minimum, nom, pastille, couleur pour la matrice)
NIVEAUX_CRITICITE = [
    (12, "Critique", "🟥", "#d73027"),
    (8, "Élevée", "🟧", "#fc8d59"),
    (4, "Modérée", "🟨", "#fee08b"),
    (1, "Faible", "🟩", "#91cf60"),
]

NOTES_POSSIBLES = (1, 2, 3, 4)


def score(probabilite, impact):
    """Criticité brute : probabilité × impact (de 1 à 16)."""
    if probabilite not in NOTES_POSSIBLES or impact not in NOTES_POSSIBLES:
        raise ValueError(f"Notes invalides : probabilité={probabilite}, impact={impact} (attendu 1 à 4)")
    return probabilite * impact


def niveau(score_criticite):
    """Renvoie (nom, pastille, couleur) du niveau correspondant à un score."""
    for minimum, nom, pastille, couleur in NIVEAUX_CRITICITE:
        if score_criticite >= minimum:
            return nom, pastille, couleur
    raise ValueError(f"Score invalide : {score_criticite}")


def numeroter(risques):
    """
    Donne à chaque risque un identifiant court (R1, R2…) dans l'ordre de la liste,
    pour pouvoir le retrouver dans la matrice. Renvoie une nouvelle liste.
    """
    return [dict(r, id=f"R{i}") for i, r in enumerate(risques, start=1)]


def evaluer(risque):
    """Ajoute à un risque son score et son niveau de criticité (copie)."""
    s = score(risque["probabilite"], risque["impact"])
    nom, pastille, couleur = niveau(s)
    return dict(risque, score=s, niveau=nom, pastille=pastille, couleur=couleur)


def matrice(risques):
    """
    Range les identifiants des risques dans les cases de la matrice.
    Renvoie un dictionnaire {(probabilite, impact): ["R1", "R5", …]}, avec les
    16 cases présentes (vides si aucun risque).
    """
    cases = {(p, i): [] for p in NOTES_POSSIBLES for i in NOTES_POSSIBLES}
    for r in risques:
        cases[(r["probabilite"], r["impact"])].append(r["id"])
    return cases


def classement(risques):
    """
    Trie les risques du plus critique au moins critique.
    À score égal, l'impact le plus fort passe devant (un risque rare mais grave
    est généralement jugé plus préoccupant qu'un risque fréquent mais bénin).
    """
    return sorted(risques, key=lambda r: (-r["score"], -r["impact"]))
