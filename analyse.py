"""
Étape 3 de la V1 : envoyer les pages choisies à Claude et récupérer les risques.

Claude répond dans un format JSON imposé (le "schéma" ci-dessous) : on est sûr
d'obtenir une liste de risques bien rangée, facile à afficher dans un tableau
et à réutiliser plus tard (matrice V2, rapport V3).
"""

import json
from pathlib import Path

import anthropic
from dotenv import load_dotenv

from prompts import CATEGORIES, CONSIGNES_SYSTEME, REFERENTIELS, construire_message

# Lit la clé API dans le fichier .env (à côté de ce fichier), sans jamais l'afficher.
load_dotenv(Path(__file__).parent / ".env")

MODELE = "claude-opus-5-5"
EFFORT = "high"        # profondeur de réflexion : low / medium / high / xhigh / max

# Prix publics du modèle, en dollars par million de tokens (pour estimer le coût).
PRIX_ENTREE = 4.00
PRIX_SORTIE = 20.00


# Le "moule" que la réponse de Claude doit respecter exactement.
SCHEMA_RISQUES = {
    "type": "object",
    "properties": {
        "risques": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "titre": {"type": "string"},
                    "categorie": {"type": "string", "enum": CATEGORIES},
                    "description": {"type": "string"},
                    "extrait": {"type": "string"},
                    "page": {"type": "integer"},
                    "referentiels": {
                        "type": "array",
                        "items": {"type": "string", "enum": REFERENTIELS},
                    },
                    # V2 — notation proposée par Claude (de 1 à 4), à valider par l'analyste
                    "probabilite": {"type": "integer", "enum": [1, 2, 3, 4]},
                    "impact": {"type": "integer", "enum": [1, 2, 3, 4]},
                    "justification_notation": {"type": "string"},
                },
                "required": ["titre", "categorie", "description", "extrait", "page", "referentiels",
                             "probabilite", "impact", "justification_notation"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["risques"],
    "additionalProperties": False,
}


class ErreurAnalyse(Exception):
    """Erreur expliquée en français, affichable telle quelle dans l'interface."""


def analyser_risques(pages_selectionnees):
    """
    Envoie les pages à Claude et renvoie (liste_des_risques, informations).

    `informations` contient le nombre de tokens utilisés et le coût estimé.
    """
    client = anthropic.Anthropic()  # utilise automatiquement ANTHROPIC_API_KEY

    try:
        # "stream" = la réponse arrive au fur et à mesure : indispensable pour les
        # longues analyses (sinon la connexion peut expirer avant la fin).
        with client.beta.messages.stream(
            model=MODELE,
            max_tokens=64000,
            system=CONSIGNES_SYSTEME,
            messages=[{"role": "user", "content": construire_message(pages_selectionnees)}],
            output_config={
                "effort": EFFORT,
                "format": {"type": "json_schema", "schema": SCHEMA_RISQUES},
            },
            # Filet de sécurité : si le modèle refuse de répondre (rare), un autre
            # modèle Claude reprend automatiquement la demande.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        ) as flux:
            reponse = flux.get_final_message()

    except anthropic.AuthenticationError:
        raise ErreurAnalyse("Clé API refusée : vérifie la ligne ANTHROPIC_API_KEY du fichier .env.")
    except anthropic.PermissionDeniedError:
        raise ErreurAnalyse("Accès refusé : vérifie que ton compte Anthropic a du crédit.")
    except anthropic.RateLimitError:
        raise ErreurAnalyse("Trop de demandes en peu de temps : attends une minute et réessaie.")
    except anthropic.BadRequestError as e:
        raise ErreurAnalyse(f"Demande refusée par l'API : {e.message}")
    except anthropic.APIConnectionError:
        raise ErreurAnalyse("Pas de connexion à l'API : vérifie ta connexion internet.")
    except anthropic.APIStatusError as e:
        raise ErreurAnalyse(f"Erreur du service ({e.status_code}) : réessaie dans quelques minutes.")

    # Pourquoi Claude s'est-il arrêté ?
    if reponse.stop_reason == "refusal":
        raise ErreurAnalyse("Claude a refusé d'analyser ce contenu.")
    if reponse.stop_reason == "max_tokens":
        raise ErreurAnalyse("Réponse trop longue, coupée avant la fin : réduis la plage de pages.")

    texte = next((b.text for b in reponse.content if b.type == "text"), "")
    try:
        risques = json.loads(texte)["risques"]
    except (json.JSONDecodeError, KeyError):
        raise ErreurAnalyse("Réponse de Claude illisible : relance l'analyse.")

    usage = reponse.usage
    informations = {
        "modele": reponse.model,
        "tokens_entree": usage.input_tokens,
        "tokens_sortie": usage.output_tokens,
        "cout_estime_dollars": round(
            usage.input_tokens / 1e6 * PRIX_ENTREE + usage.output_tokens / 1e6 * PRIX_SORTIE, 2
        ),
    }
    return risques, informations
