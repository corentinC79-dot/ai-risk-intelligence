"""
V3 — Synthèse du rapport ("executive summary") rédigée par Claude.

Claude ne reçoit QUE la liste des risques retenus avec leurs notes finales
(y compris les corrections de l'analyste) : pas le PDF. Il ne peut donc pas
ajouter d'informations nouvelles, seulement résumer ce qui a été validé.

Contrôle anti-invention : chaque risque prioritaire cité par Claude doit
correspondre à un numéro (R1, R2…) qui existe vraiment ; sinon il est retiré.
"""

from analyse import appeler_claude
from prompts import CONSIGNES_SYNTHESE, construire_message_synthese

SCHEMA_SYNTHESE = {
    "type": "object",
    "properties": {
        "vue_ensemble": {"type": "string"},
        "risques_prioritaires": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "commentaire": {"type": "string"},
                },
                "required": ["id", "commentaire"],
                "additionalProperties": False,
            },
        },
        "points_attention": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["vue_ensemble", "risques_prioritaires", "points_attention"],
    "additionalProperties": False,
}


def rediger_synthese(risques_evalues, contexte):
    """
    Demande la synthèse à Claude. Renvoie (synthese, informations).

    `synthese` = {"vue_ensemble": str,
                  "risques_prioritaires": [{"id", "titre", "commentaire"}, …],
                  "points_attention": [str, …],
                  "ids_inconnus": [numéros cités par Claude qui n'existent pas]}
    """
    synthese, informations = appeler_claude(
        CONSIGNES_SYNTHESE,
        construire_message_synthese(risques_evalues, contexte),
        SCHEMA_SYNTHESE,
        effort="medium",  # tâche de rédaction courte : pas besoin de réfléchir longtemps
    )

    titres = {r["id"]: r["titre"] for r in risques_evalues}
    valides, inconnus = [], []
    for item in synthese["risques_prioritaires"]:
        if item["id"] in titres:
            valides.append(dict(item, titre=titres[item["id"]]))
        else:
            inconnus.append(item["id"])
    synthese["risques_prioritaires"] = valides
    synthese["ids_inconnus"] = inconnus
    return synthese, informations
