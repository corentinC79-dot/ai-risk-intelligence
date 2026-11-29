"""
Contenu pédagogique : référentiels et notions clés de la gestion des risques.
Affiché dans l'onglet « Glossaire » de l'appli (utile pour réviser ses cours).
"""

REFERENTIELS = {
    "COSO": (
        "Référentiels américains de contrôle interne (COSO 2013) et de gestion des risques de "
        "l'entreprise (COSO ERM 2017). Le contrôle interne repose sur cinq composantes : "
        "environnement de contrôle, évaluation des risques, activités de contrôle, information et "
        "communication, pilotage. Dans l'outil : cité pour la fraude, la gouvernance, la conformité "
        "et les défaillances de contrôle."),
    "ISO 31000": (
        "Norme internationale de lignes directrices pour le management du risque (version 2018). "
        "Elle décrit des principes, un cadre et un processus : établir le contexte, identifier, "
        "analyser et évaluer les risques, les traiter, puis surveiller et communiquer. La méthode de "
        "l'outil (identification sourcée, notation probabilité × impact, revue par l'analyste) suit "
        "ce processus."),
    "Bâle III": (
        "Accords internationaux de réglementation bancaire adoptés après la crise de 2008, transposés "
        "en Europe par le règlement CRR et la directive CRD. Ils renforcent les fonds propres "
        "(notamment le ratio CET1), introduisent un ratio de levier et deux ratios de liquidité "
        "(LCR à court terme, NSFR à long terme). Concerne les banques."),
    "Solvabilité II": (
        "Directive européenne 2009/138/CE, appliquée depuis 2016 aux assureurs et réassureurs. Trois "
        "piliers : exigences quantitatives (capital de solvabilité requis SCR, minimum de capital "
        "requis MCR), gouvernance et gestion des risques (dont l'ORSA, l'évaluation interne des "
        "risques et de la solvabilité), et information du public et du superviseur (rapport SFCR). "
        "Équivalent de Bâle III pour l'assurance."),
    "DORA": (
        "Règlement européen (UE) 2022/2554 sur la résilience opérationnelle numérique du secteur "
        "financier, applicable depuis le 17 janvier 2025. Il impose la gestion des risques liés aux "
        "technologies de l'information et de la communication (TIC), la déclaration des incidents "
        "majeurs, des tests de résilience et la maîtrise des risques liés aux prestataires TIC."),
    "AI Act": (
        "Règlement européen (UE) 2024/1689 sur l'intelligence artificielle, entré en vigueur en août "
        "2024 avec une application progressive. Il classe les usages de l'IA selon leur niveau de "
        "risque (inacceptable, élevé, limité, minimal). Certains usages financiers sont à haut risque, "
        "comme l'évaluation de la solvabilité des particuliers ou la tarification de l'assurance vie "
        "et santé."),
}

NOTIONS = {
    "Risque": "Effet de l'incertitude sur l'atteinte des objectifs (définition de l'ISO 31000).",
    "Facteur de risque": (
        "Événement ou situation susceptible d'affecter l'entreprise. Les sociétés cotées doivent "
        "présenter leurs principaux facteurs de risque dans leur document d'enregistrement universel, "
        "classés par catégorie et par importance (règlement européen « Prospectus » 2017/1129, art. 16)."),
    "Document d'enregistrement universel (URD)": (
        "Rapport annuel réglementaire publié par les sociétés cotées et déposé auprès de l'AMF. Il "
        "contient notamment le chapitre « Facteurs de risque » analysé par l'outil."),
    "Probabilité": "Vraisemblance que le risque se matérialise sur un horizon donné (ici 1 à 3 ans).",
    "Impact": "Ampleur des conséquences si le risque se matérialise (financières, réglementaires, de réputation…).",
    "Criticité": "Combinaison de la probabilité et de l'impact. Ici : probabilité × impact, de 1 à 16.",
    "Cartographie des risques": (
        "Inventaire hiérarchisé des risques d'une organisation, souvent représenté par une matrice "
        "probabilité × impact. Outil central du pilotage des risques."),
    "Risque inhérent / risque résiduel": (
        "Le risque inhérent est le risque avant toute mesure de maîtrise ; le risque résiduel est "
        "celui qui subsiste après les contrôles et les couvertures."),
    "Appétence au risque": (
        "Niveau de risque qu'une organisation accepte de prendre pour atteindre ses objectifs. Elle "
        "est fixée par la direction et le conseil d'administration."),
    "Modèle des trois lignes": (
        "Organisation de la maîtrise des risques : 1re ligne = les métiers qui prennent les risques ; "
        "2e ligne = fonctions risques et conformité ; 3e ligne = audit interne, indépendant."),
    "Contrôle interne": (
        "Ensemble des dispositifs qui donnent une assurance raisonnable sur la maîtrise des activités, "
        "la fiabilité de l'information et la conformité aux lois (voir COSO)."),
    "Signal faible": (
        "Information encore peu visible ou ambiguë qui peut annoncer un risque émergent. L'onglet "
        "« Signaux faibles » les cherche dans l'actualité."),
    "ACPR / AMF": (
        "Autorités françaises : l'ACPR supervise les banques et les assurances ; l'AMF régule les "
        "marchés financiers et contrôle l'information publiée par les sociétés cotées."),
}
