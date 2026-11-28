"""
Étape 4 de la V1 : vérifier que chaque extrait cité par Claude existe vraiment
dans le PDF. C'est la protection contre les "hallucinations" (inventions de l'IA).

Règle du cahier des charges : pas d'extrait vérifiable = pas de risque affiché.

Trois résultats possibles pour chaque risque :
  - "verifie"      : l'extrait est bien à la page indiquée ;
  - "page_corrigee": l'extrait existe, mais sur une autre page (on corrige la page) ;
  - "introuvable"  : l'extrait n'existe nulle part dans les pages analysées.
"""

import re
import unicodedata

VERIFIE = "verifie"
PAGE_CORRIGEE = "page_corrigee"
INTROUVABLE = "introuvable"

# Un morceau d'extrait plus court que ça ne prouve rien (trop banal).
LONGUEUR_MINIMALE = 20


def normaliser(texte):
    """
    Met le texte sous une forme "neutre" pour comparer sans se faire piéger par
    la mise en page du PDF :
      - mêmes caractères pour les apostrophes et guillemets (’ ' « » " …) ;
      - tout en minuscules ;
      - suppression des espaces, retours à la ligne et tirets (un mot coupé en
        fin de ligne "réassu-\\nrance" redevient "réassurance").
    On ne touche ni aux lettres ni aux chiffres : un mot changé reste détecté.
    """
    texte = unicodedata.normalize("NFKC", texte).lower()
    texte = re.sub(r"[’‘`´]", "'", texte)
    texte = re.sub(r"[«»“”„]", '"', texte)
    texte = re.sub(r"[\s\-‐‑–—­]", "", texte)
    return texte


def morceaux(extrait):
    """
    Si Claude a coupé l'extrait avec des points de suspension ("[…]" ou "..."),
    chaque morceau doit être retrouvé. Sinon, l'extrait entier est un seul morceau.
    """
    parties = re.split(r"\[?\s*(?:…|\.\.\.)\s*\]?", extrait)
    parties = [normaliser(p) for p in parties]
    return [p for p in parties if len(p) >= LONGUEUR_MINIMALE]


def trouve_sur_page(parties, texte_page_normalise):
    return bool(parties) and all(p in texte_page_normalise for p in parties)


def verifier_extraits(risques, pages):
    """
    Ajoute à chaque risque :
      - "verification" : VERIFIE, PAGE_CORRIGEE ou INTROUVABLE ;
      - "page_citee"   : la page donnée par Claude (gardée pour la traçabilité).
    Si l'extrait est trouvé sur une autre page, "page" est corrigée.
    """
    textes = {p["page"]: normaliser(p["texte"]) for p in pages}

    resultats = []
    for risque in risques:
        r = dict(risque)  # copie : on ne modifie pas la réponse d'origine
        r["page_citee"] = r["page"]
        parties = morceaux(r["extrait"])

        if trouve_sur_page(parties, textes.get(r["page"], "")):
            r["verification"] = VERIFIE
        else:
            autres = [n for n, t in textes.items() if trouve_sur_page(parties, t)]
            if autres:
                r["verification"] = PAGE_CORRIGEE
                r["page"] = autres[0]
            else:
                r["verification"] = INTROUVABLE
        resultats.append(r)
    return resultats
