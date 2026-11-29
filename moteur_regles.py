"""
Moteur d'analyse GRATUIT (sans IA) : identification et notation des risques par règles.

Idée : dans un document d'enregistrement universel, chaque facteur de risque a
un intitulé écrit EN GRAS (souvent une phrase du type « Des variations des taux
d'intérêt pourraient avoir un effet défavorable… »), suivi d'un paragraphe
explicatif. Le moteur :
  1. repère ces intitulés grâce à la police (gras) ;
  2. range chaque risque dans une catégorie grâce à des listes de mots-clés ;
  3. propose des notes de probabilité et d'impact à partir d'indices du texte ;
  4. explique chaque note (quelles règles ont joué).

Tout est gratuit, déterministe (même document = même résultat) et explicable.
Les extraits cités sont les intitulés du document lui-même : ils sont ensuite
vérifiés comme ceux de l'IA par verification.py.
"""

import io
import re
import unicodedata

from pypdf import PdfReader

MOTEUR = "Moteur de règles (gratuit, sans IA)"

# --- 1. Repérage des intitulés en gras --------------------------------------------

GRAS = re.compile(r"bold|semibold|black|heavy|demi", re.IGNORECASE)
NUMERO_SECTION = re.compile(r"(?<![\d,])\d{1,2}(?:\.\d{1,2}){1,4}(?![\d,])")
# Formulations typiques d'un facteur de risque
VERBE_RISQUE = re.compile(
    r"\b(pourrai(?:en)?t|pourront|peu(?:t|vent)|susceptibles?|exposée?s?|"
    r"affecte(?:r|nt)?|entraîne(?:r|nt)?|nuire|défavorable|négati(?:f|ve)s?)\b", re.IGNORECASE)
# Textes en gras qui ne sont jamais des risques (en-têtes, pieds de page, tableaux)
EXCLUS = re.compile(r"document d.enregistrement universel|facteurs de risque et gestion|\b20\d\d\s+20\d\d\b",
                    re.IGNORECASE)
# « Risques de marché Une évolution… » : titre de rubrique collé à l'intitulé
RUBRIQUE_COLLEE = re.compile(r"^(Risques?\b[^.]{3,110}?)\s+((?:Une?|Les?|La|Des|Le|L’|L'|Nos|Notre|Si|En|Nous|Certain)\b.*)$")


def _morceaux_page(page):
    """Renvoie la page sous forme de morceaux (est_gras, texte), dans l'ordre de lecture."""
    morceaux = []

    def visiteur(texte, cm, tm, police, taille):
        nom = str((police or {}).get("/BaseFont", "")) if police else ""
        morceaux.append((bool(GRAS.search(nom)), texte))

    page.extract_text(visitor_text=visiteur)
    # Fusion des morceaux consécutifs de même style
    fusion = []
    for gras, texte in morceaux:
        if fusion and fusion[-1][0] == gras:
            fusion[-1] = (gras, fusion[-1][1] + texte)
        else:
            fusion.append((gras, texte))
    return fusion


def _propre(texte):
    return " ".join(texte.replace("­", "").split())


def _est_intitule_risque(texte):
    """Un intitulé de facteur de risque : une vraie phrase (pas un titre en capitales)."""
    lettres = [c for c in texte if c.isalpha()]
    if len(texte) < 45 or len(texte) > 450 or not lettres:
        return False
    if sum(c.isupper() for c in lettres) / len(lettres) > 0.5:  # TITRE EN CAPITALES
        return False
    if EXCLUS.search(texte):
        return False
    return bool(VERBE_RISQUE.search(texte))


def _decouper_gras(texte):
    """Un bloc en gras peut contenir numéro de page + titre de section + intitulé : on sépare."""
    morceaux, rubriques = [], []
    for partie in NUMERO_SECTION.split(texte):
        partie = _propre(partie)
        if not partie:
            continue
        collee = RUBRIQUE_COLLEE.match(partie)
        if collee and _est_intitule_risque(collee.group(2)):
            rubriques.append(collee.group(1))
            morceaux.append(collee.group(2))
        elif _est_intitule_risque(partie):
            morceaux.append(partie)
        elif len(partie) >= 8 and not partie.isdigit():
            rubriques.append(partie)
    return morceaux, rubriques


def extraire_facteurs(contenu_pdf, debut, fin):
    """
    Parcourt les pages [debut, fin] et renvoie la liste des facteurs de risque :
    [{"intitule", "page", "corps", "rubrique", "rang"}…] dans l'ordre du document.
    """
    lecteur = PdfReader(io.BytesIO(contenu_pdf))
    pages = {n: _morceaux_page(lecteur.pages[n - 1]) for n in range(debut, fin + 1)}

    # Un "titre" qui revient sur presque toutes les pages est un en-tête de page,
    # pas un titre de rubrique : on l'ignore.
    apparitions = {}
    for n, morceaux in pages.items():
        for r in {_propre(r.strip("| ")).upper() for g, t in morceaux if g for r in _decouper_gras(t)[1]}:
            apparitions[r] = apparitions.get(r, 0) + 1
    en_tetes = {r for r, nb in apparitions.items() if nb >= max(3, len(pages) // 3)}

    facteurs, rubrique = [], ""
    for numero, morceaux in pages.items():
        for gras, texte in morceaux:
            if gras:
                intitules, rubriques = _decouper_gras(texte)
                for r in rubriques:
                    r = _propre(r.strip("| "))
                    if (len(r) < 120 and re.search(r"risque", r, re.IGNORECASE)
                            and not EXCLUS.search(r) and r.upper() not in en_tetes):
                        rubrique = r
                for intitule in intitules:
                    facteurs.append({"intitule": intitule, "page": numero, "corps": "",
                                     "rubrique": rubrique})
            elif facteurs:
                facteurs[-1]["corps"] += " " + texte
    # Doublons (certains PDF répètent chaque page) : on garde la première occurrence.
    vus, uniques = set(), []
    for f in facteurs:
        cle = f["intitule"].lower()
        if cle not in vus:
            vus.add(cle)
            f["corps"] = _propre(f["corps"])
            uniques.append(f)
    # Rang dans la rubrique (les entreprises présentent souvent les risques majeurs en premier)
    compteur = {}
    for f in uniques:
        compteur[f["rubrique"]] = compteur.get(f["rubrique"], 0) + 1
        f["rang"] = compteur[f["rubrique"]]
    return uniques


# --- 2. Catégorie, référentiels ------------------------------------------------------

MOTS_CATEGORIES = {
    "financier": ["marché", "taux", "crédit", "liquidité", "change", "spread", "inflation",
                  "déflation", "solvabilité", "provision", "sinistr", "réassurance", "catastroph",
                  "notation", "contrepartie", "investissement", "actions", "capital", "fonds propres",
                  "financement", "rentabilité", "volatilité", "souverain", "défaut", "climat"],
    "operationnel": ["opérationnel", "cyber", "informatique", "système", "fraude", "prestataire",
                     "externalis", "continuité", "modèle", "données", "personnel", "talents",
                     "processus", "intelligence artificielle", "tiers", "technolog", "erreur",
                     "défaillance", "acquisition", "intégration", "stratégi", "réputation"],
    "reglementaire": ["réglementa", "réglementation", "conformité", "juridique", "litige",
                      "contentieux", "fiscal", "sanction", "blanchiment", "autorité", "superviseur",
                      "supervision", "protection des données", "législat", "corruption",
                      "résolution", "action collective", "prudentiel", "lois"],
}

MOTS_REFERENTIELS = {
    "DORA": ["cyber", "informatique", " tic ", "systèmes d'information", "systèmes d’information",
             "prestataires de services", "résilience opérationnelle", "externalisation"],
    "AI Act": ["intelligence artificielle", " ia ", "algorithme"],
    "COSO": ["contrôle interne", "contrôles internes", "fraude", "gouvernance", "conformité"],
}


def _sans_accents(texte):
    return "".join(c for c in unicodedata.normalize("NFD", texte) if unicodedata.category(c) != "Mn")


def _compter(texte, mots):
    t = _sans_accents(texte.lower())
    return sum(t.count(_sans_accents(m)) for m in mots)


def type_entite(texte_complet):
    """Assureur ou banque ? (pour choisir entre Solvabilité II et Bâle III)."""
    t = texte_complet.lower()
    assurance = t.count("solvabilité ii") + t.count("assureur") + t.count("réassurance")
    banque = t.count("bâle") + t.count("crr") + t.count("établissement de crédit") + t.count("bancaire")
    return "assureur" if assurance > banque else "banque"


def categoriser(f):
    scores = {c: 5 * _compter(f["rubrique"], m) + 2 * _compter(f["intitule"], m) + _compter(f["corps"][:1500], m)
              for c, m in MOTS_CATEGORIES.items()}
    return max(scores, key=scores.get)


def referentiels(f, entite):
    texte = f" {f['intitule']} {f['corps'][:600]} ".lower()
    refs = [r for r, mots in MOTS_REFERENTIELS.items() if _compter(texte, mots)]
    if _compter(texte, ["solvabilité", "fonds propres", "capital", "liquidité", "prudentiel"]):
        refs.append("Solvabilité II" if entite == "assureur" else "Bâle III")
    return refs


# --- 3. Notation par règles ------------------------------------------------------------

MATERIALISE = ["a eu", "ont eu", "déjà", "actuellement", "récemment", "au cours de l'exercice",
               "en 2024", "en 2025", "continue", "continuent", "persist", "a été", "ont été", "observé"]
INTENSITE = ["significati", "important", "majeur", "substantiel", "considérabl", "grave", "sévère"]
CIBLES = ["activité", "résultat", "solvabilité", "liquidité", "situation financière", "réputation",
          "notation", "capital", "rentabilité", "continuité", "cours de l'action"]


def noter(f):
    """
    Renvoie (probabilité, impact, justification) — chaque point vient d'une règle lisible.
    Point de départ : 2 × 2 (« possible » × « notable »), car un document d'enregistrement
    universel ne présente que des risques jugés significatifs par l'entreprise.
    """
    raisons_p, raisons_i = [], []
    texte = f"{f['intitule']} {f['corps'][:2500]}"

    p = 2
    if _compter(texte, MATERIALISE) >= 2:
        p += 1; raisons_p.append("le texte évoque un risque déjà matérialisé ou en cours")
    if f["rang"] == 1:
        p += 1; raisons_p.append("présenté en premier dans sa rubrique (ordre d'importance)")
    if len(f["corps"]) < 250:
        p -= 1; raisons_p.append("peu développé dans le document")

    i = 2
    nb_cibles = _compter(f["intitule"], CIBLES)
    if nb_cibles >= 3:
        i += 1; raisons_i.append(f"l'intitulé vise {nb_cibles} dimensions (résultats, solvabilité…)")
    if _compter(f["intitule"], INTENSITE) or _compter(f["corps"][:1500], INTENSITE) >= 3:
        i += 1; raisons_i.append("vocabulaire d'intensité (« significatif », « important »…)")
    if _compter(texte, ["solvabilité", "continuité", "survie", "résolution"]) >= 2:
        i += 1; raisons_i.append("menace évoquée sur la solvabilité ou la continuité")

    p, i = max(1, min(4, p)), max(1, min(4, i))
    justification = (f"Probabilité {p} : " + ("; ".join(raisons_p) or "niveau par défaut (« possible »)")
                     + f". Impact {i} : " + ("; ".join(raisons_i) or "niveau par défaut (« notable »)") + ".")
    return p, i, justification


# --- 4. Assemblage : même format que l'analyse par IA ------------------------------------

def _titre_court(intitule):
    """Le sujet de la phrase, avant le verbe : « Des variations des taux d'intérêt… »."""
    morceau = re.split(r"\s+(?:pourrai(?:en)?t|pourront|peu(?:t|vent)|sont susceptibles|est susceptible|"
                       r"aurai(?:en)?t|risquen?t)\b", intitule, maxsplit=1)[0]
    morceau = re.sub(r"[,\s]+(qui|dont|que|lesquel\w*)$", "", morceau.strip(" ,;:"))
    if len(morceau) > 90:
        morceau = morceau[:87].rsplit(" ", 1)[0] + "…"
    return morceau[:1].upper() + morceau[1:]


def _resume(corps):
    """Les deux premières phrases du paragraphe explicatif (texte du document)."""
    phrases = re.split(r"(?<=[.;])\s+(?=[A-ZÀ-Ý])", corps)
    texte = " ".join(phrases[:2]).strip()
    return (texte[:397] + "…") if len(texte) > 400 else (texte or "Pas de paragraphe explicatif détecté.")


def analyser_risques_gratuit(contenu_pdf, debut, fin, pages_selectionnees):
    """
    Analyse sans IA. Renvoie (liste_des_risques, informations), au même format que
    analyse.analyser_risques : le reste de l'appli fonctionne à l'identique.
    """
    facteurs = extraire_facteurs(contenu_pdf, debut, fin)
    entite = type_entite(" ".join(p["texte"] for p in pages_selectionnees))
    risques = []
    for f in facteurs:
        p, i, justification = noter(f)
        risques.append({
            "titre": _titre_court(f["intitule"]),
            "categorie": categoriser(f),
            "description": _resume(f["corps"]),
            "extrait": f["intitule"],
            "page": f["page"],
            "referentiels": referentiels(f, entite),
            "probabilite": p,
            "impact": i,
            "justification_notation": justification,
        })
    informations = {"modele": MOTEUR, "tokens_entree": 0, "tokens_sortie": 0,
                    "cout_estime_dollars": 0.0, "type_entite": entite}
    return risques, informations
