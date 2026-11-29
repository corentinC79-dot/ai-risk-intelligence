"""
V4 (version gratuite) — « Questions au document » : un moteur de recherche dans le texte.

On découpe le document en passages, puis on classe les passages selon leur
pertinence pour la question avec l'algorithme BM25 (celui des moteurs de
recherche classiques). La réponse est TOUJOURS un passage exact du document,
avec son numéro de page : pas d'invention possible.
"""

import math
import re
import unicodedata
from collections import Counter

# Mots trop courants pour aider à la recherche
MOTS_VIDES = set("""
a au aux avec ce ces cet cette dans de des du elle en et est eux il ils je la le les leur leurs
lui ma mais me meme mes moi mon ne nos notre nous on ou par pas pour qu que qui sa se ses son sur
ta te tes toi ton tu un une vos votre vous y d l s n c j m t qu est sont ete etre avoir a ont
quel quelle quels quelles comment pourquoi quoi combien plus moins tres aussi ainsi dont si
""".split())


def normaliser(texte):
    texte = unicodedata.normalize("NFD", texte.lower())
    return "".join(c for c in texte if unicodedata.category(c) != "Mn")


def mots(texte):
    """Découpe en mots utiles, sans accents, avec une racinisation très simple (pluriels)."""
    resultat = []
    for m in re.findall(r"[a-z0-9]+", normaliser(texte)):
        if m in MOTS_VIDES or len(m) < 2:
            continue
        if len(m) > 4 and m.endswith(("s", "x")):
            m = m[:-1]
        resultat.append(m)
    return resultat


def decouper_passages(pages, taille=700):
    """Découpe chaque page en passages d'environ `taille` caractères (à une fin de phrase)."""
    passages = []
    for p in pages:
        texte = " ".join(p["texte"].split())
        phrases = re.split(r"(?<=[.;:!?])\s+", texte)
        courant = ""
        for phrase in phrases:
            if len(courant) + len(phrase) > taille and courant:
                passages.append({"page": p["page"], "texte": courant.strip()})
                courant = ""
            courant += " " + phrase
        if len(courant.strip()) > 40:
            passages.append({"page": p["page"], "texte": courant.strip()})
    return passages


class Index:
    """Index de recherche BM25 sur une liste de passages {"page", "texte"}."""

    def __init__(self, passages, k1=1.5, b=0.75):
        self.passages = passages
        self.docs = [Counter(mots(p["texte"])) for p in passages]
        self.longueurs = [sum(d.values()) for d in self.docs]
        self.moyenne = (sum(self.longueurs) / len(self.longueurs)) if self.longueurs else 1
        self.k1, self.b = k1, b
        frequence = Counter(m for d in self.docs for m in d)
        n = len(self.docs)
        self.idf = {m: math.log(1 + (n - f + 0.5) / (f + 0.5)) for m, f in frequence.items()}

    def chercher(self, question, nombre=5):
        termes = [t for t in mots(question) if t in self.idf]
        resultats = []
        for i, d in enumerate(self.docs):
            score = 0.0
            for t in termes:
                f = d.get(t, 0)
                if f:
                    score += self.idf[t] * f * (self.k1 + 1) / (
                        f + self.k1 * (1 - self.b + self.b * self.longueurs[i] / self.moyenne))
            if score > 0:
                resultats.append((score, i))
        resultats.sort(reverse=True)
        meilleurs = []
        for score, i in resultats[:nombre]:
            meilleurs.append(dict(self.passages[i], score=round(score, 2), termes=termes))
        return meilleurs


def surligner(texte, termes):
    """Met en gras (Markdown) les mots de la question trouvés dans le passage."""
    if not termes:
        return texte
    def remplacer(m):
        mot = m.group(0)
        racine = normaliser(mot)
        racine = racine[:-1] if len(racine) > 4 and racine.endswith(("s", "x")) else racine
        return f"**{mot}**" if racine in termes else mot
    return re.sub(r"[\wÀ-ÿ’']+", remplacer, texte)
