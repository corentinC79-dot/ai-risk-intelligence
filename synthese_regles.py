"""
Synthèse GRATUITE du rapport (sans IA) : un texte construit par le programme à
partir des chiffres et des risques retenus. Même format que synthese.py (IA),
pour que le rapport PDF fonctionne avec les deux.

Tout ce qui est écrit est calculé : aucun risque d'invention.
"""

from collections import Counter

from criticite import classement

LIBELLES = {"financier": "financiers", "operationnel": "opérationnels", "reglementaire": "réglementaires"}
NIVEAUX_ORDRE = ["Critique", "Élevée", "Modérée", "Faible"]


def _liste(elements):
    elements = [e for e in elements if e]
    if len(elements) <= 1:
        return "".join(elements)
    return ", ".join(elements[:-1]) + " et " + elements[-1]


def rediger_synthese_gratuite(risques, contexte):
    """Renvoie (synthese, informations) au même format que synthese.rediger_synthese."""
    n = len(risques)
    if n == 0:
        vide = {"vue_ensemble": "Aucun risque n'a été retenu sur les pages analysées.",
                "risques_prioritaires": [], "points_attention": [], "ids_inconnus": []}
        return vide, {"modele": "Synthèse automatique (gratuite)", "tokens_entree": 0,
                      "tokens_sortie": 0, "cout_estime_dollars": 0.0}

    cats = Counter(r["categorie"] for r in risques)
    niveaux = Counter(r["niveau"] for r in risques)
    dominante, nb_dominante = cats.most_common(1)[0]
    tries = classement(risques)

    # 1. Vue d'ensemble
    repartition_cat = _liste([f"{cats[c]} {LIBELLES[c]}" for c in LIBELLES if cats[c]])
    repartition_niv = _liste([f"{niveaux[nv]} de niveau {nv.lower()}" for nv in NIVEAUX_ORDRE if niveaux[nv]])
    moyennes = {c: sum(r["score"] for r in risques if r["categorie"] == c) / cats[c] for c in cats}
    plus_lourde = max(moyennes, key=moyennes.get)
    refs = Counter(ref for r in risques for ref in r["referentiels"])
    vue = (f"L'analyse du document « {contexte['document']} » (pages {contexte['pages']}) a retenu {n} risques, "
           f"chacun justifié par un extrait vérifié du document : {repartition_cat}. "
           f"En criticité, on compte {repartition_niv}. "
           f"Les risques {LIBELLES[dominante]} sont les plus nombreux ({nb_dominante} sur {n}), "
           f"et les risques {LIBELLES[plus_lourde]} ont la criticité moyenne la plus élevée "
           f"({moyennes[plus_lourde]:.1f} sur 16). ")
    if refs:
        vue += ("Les référentiels les plus mobilisés sont "
                + _liste([f"{ref} ({nb} risques)" for ref, nb in refs.most_common(3)]) + ".")

    # 2. Risques prioritaires : critiques puis élevés (au plus 6)
    prioritaires = [r for r in tries if r["niveau"] in ("Critique", "Élevée")][:6] or tries[:3]
    risques_prioritaires = [{
        "id": r["id"], "titre": r["titre"],
        "commentaire": (f"Criticité {r['score']} ({r['niveau'].lower()}), probabilité {r['probabilite']} "
                        f"× impact {r['impact']}. {r['justification_notation']}")
    } for r in prioritaires]

    # 3. Points d'attention (règles simples et prudentes)
    points = []
    ajustes = [r for r in risques if r.get("ajuste")]
    if ajustes:
        points.append(f"{len(ajustes)} note(s) ont été ajustées par l'analyste "
                      f"({_liste([r['id'] for r in ajustes[:6]])}) : la justification de ces "
                      "ajustements est à documenter.")
    else:
        points.append("Toutes les notes sont celles proposées automatiquement : une revue par "
                      "l'analyste est recommandée avant diffusion.")
    peu = [r for r in risques if "peu développé" in r["justification_notation"]]
    if peu:
        points.append(f"{len(peu)} risque(s) sont peu développés dans le document "
                      f"({_liste([r['id'] for r in peu[:6]])}) : leur évaluation est à approfondir "
                      "à partir d'autres sources (rapport de gestion, SFCR, Pilier 3…).")
    if refs.get("DORA"):
        points.append(f"{refs['DORA']} risque(s) relèvent de la résilience opérationnelle numérique "
                      "(DORA) : à surveiller dans le cadre de la cartographie des risques TIC.")
    if refs.get("AI Act"):
        points.append("Des risques liés à l'intelligence artificielle sont mentionnés : le suivi des "
                      "obligations de l'AI Act est à prévoir.")
    if niveaux.get("Critique", 0) + niveaux.get("Élevée", 0) > n / 2:
        points.append("Plus de la moitié des risques sont de criticité élevée ou critique : la "
                      "calibration des notes mérite d'être revue par l'analyste.")

    synthese = {"vue_ensemble": vue, "risques_prioritaires": risques_prioritaires,
                "points_attention": points[:4], "ids_inconnus": []}
    return synthese, {"modele": "Synthèse automatique (gratuite)", "tokens_entree": 0,
                      "tokens_sortie": 0, "cout_estime_dollars": 0.0}
