"""
V5 (version gratuite) — Détection de signaux faibles dans l'actualité.

Source : flux RSS publics et gratuits de Google Actualités (aucune clé, aucun
compte). Pour chaque article récent sur l'entité, le programme cherche des
mots-clés de risque (cyberattaque, sanction, dégradation de note…) et le relie
aux risques identifiés dans le rapport.

Un « signal faible » = un article qui touche un thème de risque, surtout si ce
thème n'était pas jugé critique dans le rapport (c'est là que l'actualité peut
apprendre quelque chose de nouveau à l'analyste).
"""

import email.utils
import re
import ssl
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone

import certifi

from recherche import mots, normaliser

# Certificats de sécurité (HTTPS) fournis par certifi : fonctionne sur Mac comme en ligne.
CONTEXTE_SSL = ssl.create_default_context(cafile=certifi.where())

# Thèmes de risque surveillés dans l'actualité, avec leurs mots-clés (sans accents)
THEMES = {
    "Cybersécurité": ["cyber", "piratage", "hacker", "rancongiciel", "ransomware", "fuite de donnees",
                      "panne informatique", "incident informatique", "phishing"],
    "Sanctions et conformité": ["sanction", "amende", "enquete", "blanchiment", "corruption", "acpr",
                                "amf", "autorite", "non-conformite", "condamne", "perquisition"],
    "Litiges": ["proces", "plainte", "litige", "tribunal", "contentieux", "action collective", "class action"],
    "Notation et financement": ["note de credit", "notation", "moody", "fitch", "standard & poor", "degradation",
                                "perspective negative", "refinancement"],
    "Marchés et résultats": ["chute", "baisse", "perte", "avertissement", "plonge", "recul",
                             "provision", "depreciation", "decroche"],
    "Climat et catastrophes": ["inondation", "tempete", "catastrophe", "climat", "incendie", "secheresse",
                               "grele", "seisme", "ouragan"],
    "Gouvernance et social": ["demission", "depart", "greve", "licenciement", "plan social", "dirigeant",
                              "directeur general", "gouvernance", "restructuration"],
    "Réglementation": ["reglementation", "directive", "loi", "reforme", "bale", "solvabilite", "dora",
                       "ai act", "regulateur", "bce", "eba", "eiopa"],
}

# Lien entre un thème d'actualité et les catégories de risques du rapport
THEME_VERS_CATEGORIE = {
    "Cybersécurité": "operationnel", "Sanctions et conformité": "reglementaire", "Litiges": "reglementaire",
    "Notation et financement": "financier", "Marchés et résultats": "financier",
    "Climat et catastrophes": "financier", "Gouvernance et social": "operationnel",
    "Réglementation": "reglementaire",
}


def recuperer_actualites(requete, nombre=40, delai=10):
    """Récupère les articles récents de Google Actualités (France, en français)."""
    url = ("https://news.google.com/rss/search?q=" + urllib.parse.quote(requete)
           + "&hl=fr&gl=FR&ceid=FR:fr")
    demande = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (veille-risques)"})
    with urllib.request.urlopen(demande, timeout=delai, context=CONTEXTE_SSL) as reponse:
        racine = ET.fromstring(reponse.read())
    articles = []
    for item in racine.iter("item"):
        titre = item.findtext("title", "")
        source = item.findtext("source", "")
        # Google ajoute « - Nom du média » à la fin du titre
        if source and titre.endswith(" - " + source):
            titre = titre[: -len(source) - 3]
        try:
            date = email.utils.parsedate_to_datetime(item.findtext("pubDate", ""))
        except (TypeError, ValueError):
            date = None
        articles.append({"titre": titre, "lien": item.findtext("link", ""), "source": source, "date": date})
        if len(articles) >= nombre:
            break
    return articles


def themes_article(titre):
    t = f" {normaliser(titre)} "
    return [theme for theme, mots_cles in THEMES.items()
            if any(re.search(r"\b" + re.escape(m), t) for m in mots_cles)]


def risques_lies(titre, risques, minimum=2):
    """Risques du rapport qui partagent au moins `minimum` mots significatifs avec l'article."""
    mots_article = set(mots(titre))
    lies = []
    for r in risques:
        communs = mots_article & set(mots(r["titre"] + " " + r["extrait"]))
        if len(communs) >= minimum:
            lies.append(r["id"])
    return lies


def analyser_signaux(articles, risques):
    """
    Pour chaque article : thèmes détectés, catégorie, risques liés, et niveau du signal.
      - « Fort »   : thème de risque + lien avec un risque du rapport déjà élevé ou critique ;
      - « Faible » : thème de risque sur un sujet jugé peu critique ou absent du rapport
                     (c'est le vrai « signal faible » : à examiner) ;
      - « Neutre » : aucun thème de risque détecté.
    """
    par_id = {r["id"]: r for r in risques}
    resultats = []
    maintenant = datetime.now(timezone.utc)
    for a in articles:
        themes = themes_article(a["titre"])
        lies = risques_lies(a["titre"], risques)
        if not themes:
            niveau = "Neutre"
        elif any(par_id[i]["niveau"] in ("Critique", "Élevée") for i in lies):
            niveau = "Fort"
        else:
            niveau = "Faible"
        age = (maintenant - a["date"]).days if a["date"] else None
        resultats.append(dict(a, themes=themes, risques_lies=lies, signal=niveau, age_jours=age,
                              categories=sorted({THEME_VERS_CATEGORIE[t] for t in themes})))
    return resultats
