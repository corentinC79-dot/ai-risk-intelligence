"""
Étape 1 de la V1 : lire un PDF et extraire son texte, page par page.

On garde le numéro de chaque page : c'est indispensable pour que chaque
risque identifié plus tard puisse citer "son" extrait avec la bonne page.
"""

from pypdf import PdfReader


def extraire_pages(fichier_pdf):
    """
    Lit un PDF et renvoie une liste de pages.

    `fichier_pdf` peut être :
      - un chemin vers un fichier (ex. "donnees/rapport.pdf"),
      - ou un fichier importé via l'interface Streamlit.

    Chaque page est un petit dictionnaire : {"page": 1, "texte": "..."}
    (la numérotation commence à 1, comme dans un lecteur PDF).
    """
    lecteur = PdfReader(fichier_pdf)

    # Certains PDF sont protégés par un mot de passe : on ne peut pas les lire.
    if lecteur.is_encrypted:
        raise ValueError("Ce PDF est protégé par un mot de passe : impossible de le lire.")

    pages = []
    for numero, page in enumerate(lecteur.pages, start=1):
        texte = page.extract_text() or ""  # "" si la page n'a pas de texte
        pages.append({"page": numero, "texte": texte.strip()})

    return pages


def resume_lecture(pages):
    """
    Donne quelques chiffres pour vérifier que la lecture s'est bien passée.
    Une page "vide" est souvent une image scannée (le texte n'est pas lisible).
    """
    pages_vides = [p["page"] for p in pages if not p["texte"]]
    nb_caracteres = sum(len(p["texte"]) for p in pages)
    return {
        "nb_pages": len(pages),
        "nb_pages_vides": len(pages_vides),
        "pages_vides": pages_vides,
        "nb_caracteres": nb_caracteres,
    }


def suggerer_plage(pages, mot_cle="facteurs de risque"):
    """
    Propose automatiquement les pages du chapitre des risques.

    Méthode simple : on repère les pages qui contiennent le mot-clé, puis on
    garde la plus longue suite de pages consécutives. Cela évite le sommaire
    (où le mot apparaît sur quelques pages isolées) et cible le vrai chapitre.

    Renvoie (première_page, dernière_page), ou None si rien n'est trouvé.
    Ce n'est qu'une suggestion : l'utilisateur peut toujours la corriger.
    """
    numeros = [p["page"] for p in pages if mot_cle in p["texte"].lower()]
    if not numeros:
        return None

    meilleure = (numeros[0], numeros[0])
    debut = precedent = numeros[0]
    for n in numeros[1:]:
        if n != precedent + 1:          # la suite est interrompue
            debut = n
        precedent = n
        if precedent - debut > meilleure[1] - meilleure[0]:
            meilleure = (debut, precedent)
    return meilleure


def estimer_tokens(texte):
    """
    Estimation de la taille d'un texte pour l'IA.
    Mesuré sur le rapport AXA : 1 token ≈ 2,4 caractères (texte français avec
    beaucoup de chiffres et de mise en page).
    """
    return int(len(texte) / 2.4)


# --- Petit test depuis le terminal -----------------------------------------
# Commande : .venv/bin/python lecture_pdf.py chemin/vers/rapport.pdf
if __name__ == "__main__":
    import sys

    if len(sys.argv) != 2:
        print("Utilisation : .venv/bin/python lecture_pdf.py chemin/vers/rapport.pdf")
        sys.exit(1)

    from pathlib import Path

    chemin = Path(sys.argv[1])
    if not chemin.exists():
        print(f"Fichier introuvable : {chemin}")
        dossier = chemin.parent
        if dossier.is_dir():
            pdfs = sorted(p.name for p in dossier.glob("*.pdf"))
            print(f"PDF présents dans '{dossier}' : {pdfs or 'aucun'}")
        else:
            print(f"Le dossier '{dossier}' n'existe pas non plus (attention aux accents).")
        sys.exit(1)

    pages = extraire_pages(chemin)
    resume = resume_lecture(pages)

    print(f"Nombre de pages      : {resume['nb_pages']}")
    print(f"Nombre de caractères : {resume['nb_caracteres']}")
    print(f"Pages sans texte     : {resume['nb_pages_vides']}")
    if resume["pages_vides"]:
        print(f"  -> pages {resume['pages_vides'][:20]} (images scannées ?)")

    premiere = next((p for p in pages if p["texte"]), None)
    if premiere:
        print(f"\nDébut de la page {premiere['page']} :")
        print(premiere["texte"][:300])
