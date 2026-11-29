"""
Exports gratuits : registre des risques en Excel, et sauvegarde / réouverture
d'une analyse au format JSON (pour la reprendre plus tard sans tout refaire).
"""

import io
import json
from datetime import date

import pandas as pd

from criticite import classement

VERSION_SAUVEGARDE = 1
CATEGORIES = {"financier": "Financier", "operationnel": "Opérationnel", "reglementaire": "Réglementaire"}


def registre_excel(risques, ecartes, contexte):
    """Registre des risques au format Excel (.xlsx), le format des équipes risques."""
    registre = pd.DataFrame([{
        "Rang": rang, "N°": r["id"], "Risque": r["titre"], "Catégorie": CATEGORIES[r["categorie"]],
        "Probabilité": r["probabilite"], "Impact": r["impact"], "Criticité": r["score"],
        "Niveau": r["niveau"], "Notes": "Ajustées par l'analyste" if r.get("ajuste") else "Proposées",
        "Probabilité proposée": r.get("probabilite_ia", r["probabilite"]),
        "Impact proposé": r.get("impact_ia", r["impact"]),
        "Description": r["description"], "Extrait cité": r["extrait"], "Page": r["page"],
        "Vérification": "Page corrigée" if r["verification"] == "page_corrigee" else "Vérifié",
        "Référentiels": ", ".join(r["referentiels"]), "Justification de la note": r["justification_notation"],
    } for rang, r in enumerate(classement(risques), start=1)])
    infos = pd.DataFrame({"Champ": ["Entité", "Document", "Pages", "Moteur", "Date de l'export",
                                    "Avertissement"],
                          "Valeur": [contexte.get("entite", ""), contexte.get("document", ""),
                                     contexte.get("pages", ""), contexte.get("modele", ""),
                                     date.today().strftime("%d/%m/%Y"),
                                     "Outil d'aide à l'analyse : résultats à valider par un professionnel."]})
    tampon = io.BytesIO()
    with pd.ExcelWriter(tampon, engine="openpyxl") as excel:
        infos.to_excel(excel, sheet_name="Informations", index=False)
        registre.to_excel(excel, sheet_name="Registre des risques", index=False)
        if ecartes:
            pd.DataFrame([{"Risque": r["titre"], "Page indiquée": r.get("page_citee"),
                           "Extrait introuvable": r["extrait"]} for r in ecartes]
                         ).to_excel(excel, sheet_name="Risques écartés", index=False)
        for feuille in excel.sheets.values():  # largeur de colonnes lisible
            for colonne in feuille.columns:
                largeur = max(len(str(c.value or "")) for c in colonne[:50])
                feuille.column_dimensions[colonne[0].column_letter].width = min(60, max(10, largeur + 2))
    return tampon.getvalue()


def sauvegarder(analyse, notes):
    """Analyse + notes de l'analyste -> fichier JSON téléchargeable."""
    contenu = {"version": VERSION_SAUVEGARDE, "date": date.today().isoformat(),
               "contexte": analyse["contexte"], "infos": analyse["infos"],
               "risques": analyse["risques"], "notes": notes}
    return json.dumps(contenu, ensure_ascii=False, indent=1).encode("utf-8")


def ouvrir(octets):
    """Fichier JSON -> (analyse, notes). Lève ValueError si le fichier n'est pas reconnu."""
    try:
        contenu = json.loads(octets.decode("utf-8"))
        analyse = {"contexte": contenu["contexte"], "infos": contenu["infos"], "risques": contenu["risques"]}
        notes = {k: tuple(v) for k, v in contenu.get("notes", {}).items()}
    except (ValueError, KeyError, UnicodeDecodeError, AttributeError) as e:
        raise ValueError("Ce fichier n'est pas une sauvegarde d'AI Risk Intelligence.") from e
    return analyse, notes
