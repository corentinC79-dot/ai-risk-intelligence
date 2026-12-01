# AI Risk Intelligence — Cahier des charges

## Contexte et profil de l'utilisateur

- Le porteur du projet est un futur étudiant en **Risk Management / Conformité** (rentrée septembre 2027).
- **Il ne sait pas coder.** Claude doit :
  - répondre et expliquer **en français**, simplement, sans jargon non expliqué ;
  - détailler **chaque étape** (ce qu'on fait, pourquoi, comment vérifier que ça marche) ;
  - donner les commandes à taper une par une, avec ce qu'elles font ;
  - avancer par petites étapes et valider avec l'utilisateur avant de passer à la suite.

## Objectif

Plateforme web capable d'analyser les risques d'une entreprise ou d'une institution financière à partir de documents publics :

- Analyse automatique des rapports financiers (PDF).
- Identification des risques **financiers, opérationnels et réglementaires**.
- Analyse des rapports annuels et des documents d'enregistrement universel (documents de référence).
- Cartographie des risques avec **matrice de criticité** (probabilité × impact).
- Détection des **signaux faibles** dans l'actualité.
- Génération d'un **rapport Risk Management**.
- **Chatbot** répondant aux questions en s'appuyant uniquement sur les documents analysés.

## Feuille de route (versions)

On construit **une version à la fois**, dans l'ordre. Ne pas commencer une version tant que la précédente ne fonctionne pas.

| Version | Contenu |
|---|---|
| **V1** | Import d'un PDF + identification des risques financiers, opérationnels et réglementaires, **chaque risque accompagné de son extrait source** (citation + page). |
| **V2** | Matrice de criticité (probabilité × impact) à partir des risques identifiés. |
| **V3** | Rapport Risk Management exportable (ex. PDF ou Word). |
| **V4** | Chatbot sur les documents analysés (réponses sourcées). |
| **V5** | Détection de signaux faibles dans l'actualité (sources publiques). |

## Référentiels méthodologiques

L'analyse et le vocabulaire doivent s'appuyer sur :

- **COSO** (ERM / contrôle interne)
- **ISO 31000** (management du risque)
- **Bâle III** (risques bancaires, fonds propres, liquidité)
- **Solvabilité II** (équivalent prudentiel de Bâle III pour les assureurs ; ajouté après le test sur AXA)
- **DORA** (résilience opérationnelle numérique du secteur financier)
- **AI Act** (règlement européen sur l'intelligence artificielle)

## Contraintes techniques et éthiques

- **Langage / interface** : Python + Streamlit.
- **100 % gratuit** (décision de l'utilisateur, 29/11/2026) : moteur par défaut **sans IA** (règles). L'API Claude (payante) reste une **option facultative**, visible seulement si une clé est configurée. La clé API ne doit **jamais** être écrite dans le code ni publiée sur GitHub (utiliser un fichier `.env` ignoré par git, ou les secrets Streamlit).
- **Données publiques uniquement** (rapports annuels publiés, actualité publique). Aucune donnée confidentielle ou personnelle.
- **Traçabilité** : chaque risque identifié doit être **justifié par un extrait du document** (citation exacte + numéro de page). Pas d'extrait = pas de risque affiché.
- **Assistance, pas décision** : l'outil assiste ; **un professionnel valide**. L'interface et le rapport doivent l'indiquer clairement.
- Code simple, lisible et commenté en français, pour qu'un débutant puisse le comprendre.

## Critères de réussite

- [x] Démo accessible en ligne : https://ai-risk-intelligence.streamlit.app
- [x] Code publié sur GitHub (public).
- [x] README expliquant la **méthode** (comment les risques sont identifiés, notés et sourcés, lien avec les référentiels, limites de l'outil).
- [x] Testé sur **2 à 3 rapports annuels réels** (AXA, Société Générale).

## Choix techniques

- **Python 3.14** + environnement virtuel `.venv/` (bibliothèques dans `requirements.txt`).
- **Bibliothèques** : `streamlit`, `pypdf` (+ `fonttools`), `pandas`, `altair` (graphiques), `reportlab` (PDF), `openpyxl` (Excel), `certifi` (HTTPS pour la veille) ; option IA : `anthropic`, `python-dotenv`.
- **Option IA** : `claude-opus-5-5` (réflexion adaptative, effort réglé explicitement).
- **Thème visuel** : `.streamlit/config.toml` (clair, bleu marine) + CSS dans `app.py`.
- **Sorties structurées** : Claude renvoie les risques au format JSON imposé (schéma fixe), pour pouvoir les afficher dans un tableau et les réutiliser en V2/V3.
- **Lancer l'appli** : `.venv/bin/streamlit run app.py`.

## Plan détaillé de la V1

**Objectif** : importer un rapport annuel PDF et obtenir la liste des risques, chacun justifié par un extrait vérifié.

Étapes, dans l'ordre (chacune testée avant la suivante) :

1. **Lire le PDF** (`pypdf`) : extraire le texte page par page, en gardant le numéro de page.
2. **Interface minimale** (`app.py`) : bouton d'import du PDF, affichage du nombre de pages, avertissement « l'outil assiste, un professionnel valide ».
3. **Analyse par Claude** : envoyer le texte (avec numéros de page) et demander les risques au format JSON, un risque = 
   - `titre`, `categorie` (financier / opérationnel / réglementaire), `description`,
   - `extrait` (citation **mot pour mot**), `page`,
   - `referentiel` (COSO, ISO 31000, Bâle III, DORA, AI Act — si pertinent).
4. **Vérification anti-invention** : le code Python vérifie que chaque `extrait` existe réellement à la page indiquée. Si non trouvé → le risque est marqué « extrait non vérifié » (ou écarté).
5. **Affichage** : tableau des risques filtrable par catégorie, avec l'extrait et la page.
6. **Test** sur un vrai rapport annuel public (ex. document d'enregistrement universel d'une banque française).

Structure prévue :

```
app.py            → interface Streamlit
lecture_pdf.py    → extraction du texte page par page
analyse.py        → appel à Claude (fonction commune `appeler_claude`)
synthese.py       → V3 : synthèse du rapport rédigée par Claude
rapport_pdf.py    → V3 : mise en page du rapport PDF
verification.py   → vérification des extraits dans le PDF (anti-invention)
prompts.py        → instructions données à Claude (méthode d'analyse)
criticite.py      → V2 : score, niveau et matrice de criticité
tests/            → tests automatiques gratuits (.venv/bin/python tests/test_verification.py, tests/test_criticite.py, tests/test_rapport_pdf.py)
```

**Prérequis côté utilisateur** : créer une clé API sur console.anthropic.com (compte + moyen de paiement, coût de quelques centimes à quelques euros par rapport analysé), puis la coller dans un fichier `.env` (copie de `.env.example`).

## Plan détaillé de la V2 — matrice de criticité

**Objectif** : placer chaque risque vérifié sur une matrice probabilité × impact, avec des notes proposées par l'IA et **corrigeables par l'analyste**.

**Constat de départ** (AXA, Société Générale) : les rapports présentent leurs risques **par ordre d'importance** (AXA : « par ordre de matérialité », combinant probabilité et impact ; SG : risques majeurs en premier dans chaque catégorie), mais **ne donnent aucune note chiffrée**. Les notes sont donc des propositions, à valider.

**Choix validés par l'utilisateur** :
- Échelle **4 niveaux** (grille 4×4).
- **L'IA propose, l'analyste corrige** dans l'appli ; chaque note porte un statut « proposé par l'IA » ou « ajusté par l'analyste ».

**Échelles** (à inscrire dans `prompts.py`) :

| Niveau | Probabilité (horizon 1-3 ans) | Impact |
|---|---|---|
| 1 Faible | peu probable | effet limité, absorbable dans l'activité courante |
| 2 Modéré | possible | effet notable sur une activité ou un résultat |
| 3 Élevé | probable | effet significatif sur les résultats, la solvabilité ou la réputation du groupe |
| 4 Très élevé | quasi certain ou déjà en cours | menace sur la solvabilité, la continuité ou sanction majeure |

**Criticité = probabilité × impact** : 1-3 faible (vert), 4-6 modérée (jaune), 8-9 élevée (orange), 12-16 critique (rouge).

**Règles de notation données à Claude** : s'appuyer uniquement sur le document (ordre de présentation, montants et sensibilités chiffrées, vocabulaire comme « significatif », mesures de maîtrise décrites) ; justification courte obligatoire ; dire quand le document donne peu d'éléments.

Étapes, dans l'ordre :

1. **Méthode** (`prompts.py`) : échelles et règles de notation ; schéma JSON enrichi (`probabilite`, `impact` de 1 à 4, `justification_notation`). Notation dans le **même appel** que l'identification (pas de coût supplémentaire de lecture).
2. **Calcul** (`criticite.py`) : score, niveau, couleur ; regroupement des risques par case de la matrice. Tests gratuits dans `tests/`.
3. **Interface** (`app.py`) : tableau éditable des notes (statut IA / analyste), matrice 4×4 colorée avec les numéros des risques (R1, R2…), classement des risques les plus critiques.
4. **Tests** : affichage en mode test (sans appel payant), puis analyses réelles AXA + Société Générale (≈ 1 $ chacune).
5. Sauvegarde sur GitHub.

## Plan détaillé de la V3 — rapport Risk Management exportable

**Choix validés par l'utilisateur** : export **PDF** ; **synthèse rédigée par l'IA** en tête du rapport, marquée « projet rédigé par l'IA, à valider ».

**Principe** : le rapport reprend l'état de l'appli **au moment de l'export**, y compris les notes corrigées par l'analyste. Les corrections se font donc dans l'appli avant d'exporter (le PDF n'est pas modifiable).

**Contenu du rapport** :
1. Page de garde : entité analysée, document source, pages analysées, date, analyste (facultatif).
2. Avertissement : outil d'aide, résultats à valider par un professionnel, données publiques.
3. **Synthèse** (IA) : principaux constats, risques critiques et élevés, points d'attention. Rédigée **uniquement** à partir des risques retenus et de leurs notes finales.
4. Méthodologie : ciblage du chapitre, catégories, règles de preuve, vérification automatique des extraits, échelles de notation, référentiels, modèle utilisé.
5. Matrice de criticité 4×4 colorée.
6. Classement des risques (rang, criticité, P × I, notes IA / ajustées, catégorie).
7. Fiches détaillées : description, extrait cité + page + statut de vérification, référentiels, notation et justification (avec la note d'origine de l'IA si ajustée).
8. Annexes : risques écartés (extrait introuvable), échelles.

**Choix techniques** : bibliothèque `reportlab` (PDF en Python) ; police Helvetica intégrée (aucun fichier de police à fournir, fonctionne aussi en ligne) avec nettoyage des caractères qu'elle ne sait pas afficher (émojis, ≈, ≥…).

Étapes, dans l'ordre :
1. **Synthèse** (`synthese.py` + consignes dans `prompts.py`) : appel à Claude sur la liste des risques retenus (≈ quelques centimes). Test réel.
2. **PDF** (`rapport_pdf.py`) : construction du rapport ; tests gratuits à partir d'un résultat enregistré (relecture du texte du PDF + vérification visuelle).
3. **Interface** (`app.py`) : section « 5. Rapport » : champs entité / analyste, bouton « Générer le rapport », bouton de téléchargement.
4. **Tests** dans l'appli, puis sauvegarde GitHub.

## Virage « 100 % gratuit » (29/11/2026)

Demande de l'utilisateur : « fais de toi-même le meilleur site gratuit ». Réalisé :
- `moteur_regles.py` : identification sans IA. Repère les **intitulés de risques en gras** (police lue par pypdf `visitor_text`), découpe les blocs gras (numéros de section, titres de rubrique collés), ignore les en-têtes de page répétés, catégorise par mots-clés (rubrique ×5, intitulé ×2, corps ×1), détecte assureur/banque (Solvabilité II / Bâle III), note par règles explicables (base 2×2 ; P +1 matérialisé, +1 premier de rubrique, −1 peu développé ; I +1 ≥ 3 dimensions, +1 intensité, +1 solvabilité/continuité). Extrait = intitulé (vérifié par `verification.py`).
- `synthese_regles.py` : synthèse calculée (même format que `synthese.py`).
- `recherche.py` : V4 gratuite, recherche BM25 (passages exacts + page).
- `signaux.py` : V5 gratuite, Google Actualités RSS (`certifi` pour HTTPS), thèmes par mots-clés, signal Fort / Faible / Neutre.
- `exports.py` : registre Excel, sauvegarde/réouverture JSON. `glossaire.py` : référentiels et notions.
- `exemples/` : analyses AXA et Société Générale pré-calculées (moteur gratuit), chargées par défaut.
- `app.py` réécrit : menu de gauche (Exemple / Importer un PDF / Rouvrir une sauvegarde ; moteur Gratuit ou IA si clé), 9 onglets (Accueil, Risques, Matrice, Tableau de bord, Questions, Signaux faibles, Comparer, Rapports & exports, Glossaire). L'onglet Matrice est exécuté en premier dans le code car ses notes servent aux autres onglets.
- Résultats moteur gratuit : AXA 26 risques, 26/26 vérifiés (3 critiques, 6 élevés, 17 modérés) ; SG 24 risques, 24/24 (3/3/18).
- Tests : `tests/test_gratuit.py` 21/21 (faux URD généré avec reportlab), + 20/20, 23/23, 8/8 ; test de l'appli en mode test (exemples, import PDF gratuit, question, rapport, exports) et vérification visuelle (accueil, tableau de bord, veille : 40 articles, 3 signaux faibles).
- `README.md` rédigé (méthode, résultats, installation, tests, limites).

## État d'avancement

- [x] Cahier des charges rédigé.
- [x] Fichiers de base créés : `.gitignore`, `requirements.txt`, `.env.example`, environnement `.venv/` installé.
- [ ] Clé API créée et placée dans `.env` (à faire par l'utilisateur).
- [x] V1 — étape 1 : lecture du PDF (`lecture_pdf.py`). Testé sur un PDF fictif et sur un vrai rapport : URD 2025 d’AXA (`donnees/axa_urd_2025.pdf`, 575 pages, 4,5 millions de caractères, aucune page vide, ~24 s de lecture). À noter pour l'étape 4 : le texte extrait contient des espaces en trop → normaliser les espaces avant de comparer les extraits.
- **Constat important pour l'étape 3** : un URD complet (~4,5 M caractères ≈ plus d'1 million de tokens) **ne tient pas** dans une seule requête à Claude et coûterait cher. Il faut cibler le chapitre « Facteurs de risque » (chez AXA : à partir de la page ~298) → prévoir dans l'interface le choix d'une plage de pages, avec éventuellement une détection automatique du chapitre. Coût estimé alors : quelques dizaines de centimes par analyse.
- Le dossier des PDF s’appelle `donnees/` (sans accent, pour correspondre au `.gitignore`). Un nom unique par rapport (entreprise + année) pour éviter les écrasements : `axa_urd_2025.pdf` (assureur), `societe_generale_urd_2025.pdf` (banque, 756 pages, pour tester Bâle III).
- [x] V1 — étape 2 : interface minimale (`app.py`) : import du PDF, chiffres de lecture, avertissement « un professionnel valide », détection automatique du chapitre « Facteurs de risque » (`suggerer_plage` : plus longue suite de pages consécutives contenant le mot-clé), choix de la plage de pages, estimation des tokens (alerte au-delà de 200 000). Sur AXA : pages 298 à 349 détectées (juste avant les états financiers), 52 pages ≈ 140 000 tokens. Bouton « Lancer l'analyse » présent mais désactivé.
- [x] Clé API dans `.env` (ne jamais lire ni afficher son contenu).
- [x] V1 — étape 3 : analyse par Claude. `prompts.py` = méthode (consignes, règles de preuve, catégories, référentiels autorisés) ; `analyse.py` = appel en streaming, sortie JSON imposée (schéma), effort `high`, repli automatique en cas de refus (`fallbacks="default"`), erreurs expliquées en français, coût estimé ; `app.py` = bouton d'analyse, résultats gardés en mémoire, compteurs, filtre par catégorie, tableau, détail avec extrait.
  - Test AXA p. 298-349 : 25 risques (11 financiers, 7 opérationnels, 7 réglementaires), ~2 min, 226 765 tokens lus, 11 741 écrits, ≈ 1,14 $. Contrôle manuel : **25/25 extraits retrouvés mot pour mot à la bonne page** (après normalisation des espaces et de la casse).
  - Estimation des tokens corrigée : 1 token ≈ 2,4 caractères (et non 4) ; seuil d'alerte relevé à 300 000.
  - **Solvabilité II ajouté** aux référentiels autorisés (`prompts.py`), avec une consigne : ne citer un référentiel prudentiel que s'il concerne le type d'entité (banque → Bâle III, assureur → Solvabilité II). Pas encore re-testé sur AXA (≈ 1 $ par analyse).
- [x] V1 — étape 4 : `verification.py`. Comparaison après normalisation (minuscules, apostrophes/guillemets unifiés, espaces, retours à la ligne et tirets supprimés ; lettres et chiffres intacts) ; extraits avec « […] » découpés en morceaux (≥ 20 caractères chacun, tous sur la même page). Trois statuts : ✅ vérifié / 🔁 page corrigée (extrait trouvé sur une autre page, page d'origine conservée dans `page_citee`) / ❌ introuvable → risque **écarté** du tableau mais montré dans une section « Risques écartés » (transparence).
  - `tests/test_verification.py` : 8 cas pièges (mise en page, mot coupé, apostrophes, mauvaise page, points de suspension, citation inventée, un mot changé, citation trop courte) → 8/8.
  - AXA : 25/25 vérifiés. Test de l'affichage avec 2 risques piégés (mauvaise page, citation inventée) → bien corrigé / écarté.
- [x] V1 — étape 5 : affichage (fait avec les étapes 3 et 4).
- [x] V1 — étape 6 : analyses réelles dans l'appli par l'utilisateur sur AXA (assureur) et Société Générale (banque) : fonctionnent. Détails (nombre de risques, citation de Bâle III / Solvabilité II) non relevés — à noter dans le README lors de sa rédaction.
- **V1 terminée.**
- [x] V2 — plan validé (échelle 4×4, IA propose / analyste corrige).
- [x] V2 — étape 1 : `prompts.py` (constantes `NIVEAUX`, `ECHELLE_PROBABILITE`, `ECHELLE_IMPACT` + section NOTATION des consignes) et schéma JSON de `analyse.py` (`probabilite`, `impact` ∈ {1,2,3,4}, `justification_notation`). Test réel sur AXA p. 300-307 : 24 risques, 24/24 extraits vérifiés, notes différenciées (8 cases distinctes, scores de 2 à 12), justifications citant le document et signalant le manque d'éléments ; 0,44 $ (39 k tokens lus, 14 k écrits). La notation allonge la réponse : prévoir ≈ 1,5 $ pour le chapitre complet d'AXA.
- [x] V2 — étape 2 : `criticite.py` — `score` (P × I, refuse les notes hors 1-4), `niveau` (Faible/Modérée/Élevée/Critique + pastille + couleur), `numeroter` (R1, R2…), `evaluer`, `matrice` (16 cases), `classement` (score puis impact décroissant). `tests/test_criticite.py` : 20/20 (dont valeurs limites des seuils). Essai sur le résultat AXA p. 300-307 : 2 critiques, 6 élevés, 15 modérés, 1 faible.
- [x] V2 — étape 3 : section « 4. Matrice de criticité » dans `app.py` : échelles affichées, tableau éditable (`st.data_editor`, listes 1-4 pour P et I, justification de l'IA en lecture seule), bouton « Revenir aux notes proposées par l'IA » (change la clé du tableau), compteurs (notes ajustées, nombre par niveau), matrice 4×4 en HTML (cases colorées, numéros R1… avec nom au survol), classement (Rang, N°, Risque, Criticité, P × I, Notes 🤖 IA / 👤 Ajustées avec rappel de la note IA, Catégorie). Numéros R1… aussi dans le tableau et les détails de la section 3.
  - Tests : affichage en mode test sans erreur ; vérification visuelle dans le navigateur avec une copie de démonstration (résultat AXA chargé automatiquement) : modification de R8 (P 1 → 3) → 1/24 ajustée, R8 déplacé dans la matrice, compteurs mis à jour ; retour aux notes IA → 0/24.
- [x] V2 — étape 4 : testée par l'utilisateur dans l'appli : « la base est bien ». Détails (nombre de risques, Solvabilité II cité ou non) non relevés.
- **V2 terminée.**
- [x] V3 — plan validé (PDF + synthèse IA).
- [x] V3 — étape 1 : synthèse. `analyse.py` : appel à Claude factorisé dans `appeler_claude(consignes, message, schema, effort)` (réutilisé par l'analyse et la synthèse). `prompts.py` : `CONSIGNES_SYNTHESE` (règle de source unique : seulement les risques retenus et leurs notes finales) + `construire_message_synthese`. `synthese.py` : `rediger_synthese` (vue d'ensemble, risques prioritaires, points d'attention), effort `medium`, numéros R… inconnus retirés (`ids_inconnus`).
  - Test réel sur le résultat AXA p. 300-307 avec une correction simulée (R8 P1 → 3) : 17 s, 0,06 $. Chiffres de la synthèse contrôlés (17 financiers / 4 opérationnels / 3 réglementaires ; 2 critiques / 6 élevés / 16 modérés) : exacts. La correction de l'analyste est bien prise en compte et même signalée comme « à documenter ».
- [x] V3 — étape 2 : `rapport_pdf.py` (reportlab, Helvetica + `nettoyer` : caractères hors cp1252 remplacés ou retirés, &, <, > échappés). `generer_rapport_pdf(risques, ecartes, synthese, contexte)` → octets du PDF. Contenu : page de garde + avertissement, synthèse (chiffres clés colorés, vue d'ensemble, prioritaires, points d'attention), méthodologie + échelles, matrice 4×4 colorée, classement, fiches détaillées (bandeau coloré, citation encadrée, statut de vérification, notation IA/ajustée, justification), annexe des risques écartés. Pied de page « projet assisté par IA, à valider » + numéro de page.
  - `tests/test_rapport_pdf.py` : 23/23 (contenu relu dans le PDF, note ajustée, page corrigée, caractères spéciaux). Vérification visuelle des pages (rendu en images) sur le résultat AXA : 15 pages, propre ; Solvabilité II bien cité sur AXA.
- [x] V3 — étape 3 : section « 5. Rapport Risk Management (PDF) » dans `app.py` : champs « Entité analysée » (obligatoire, bouton grisé sinon) et « Analyste » ; bouton « Générer le rapport » (synthèse Claude puis PDF, résultat gardé en mémoire) ; message « Rapport prêt » avec coût ; bouton « Télécharger le rapport PDF » (nom de fichier sans accents : `rapport_risques_<entite>_<date>.pdf`) ; avertissement si les notes ou l'entité changent après la génération (« empreinte »).
  - Tests : mode test (bouton grisé sans entité, génération, téléchargement présent, avertissement après changement) et navigateur avec la copie de démonstration : OK.
  - Exemple de rapport pour l'utilisateur : `donnees/exemple_rapport_axa.pdf` (non publié sur GitHub).
- [x] V3 — étape 4 : remplacée par le test complet de la version gratuite (voir « Virage 100 % gratuit »). L'ancien test IA reste possible si l'utilisateur recharge son crédit. Tenté par Claude (seul l'import simulé) le 29/11/2026 : 1er essai, analyse OK en 178 s mais résultat perdu (bug du script de test, ≈ 1,5 $ perdus) ; 2e essai bloqué : **crédit API épuisé**. À relancer après recharge du crédit (script : enregistre l'analyse dès qu'elle arrive).
  - Ajout : message clair en français quand le crédit API est épuisé (`analyse.py`).

## Idées pour plus tard
- **Refonte visuelle de l'appli** (demandée par l'utilisateur : « un site très beau »), à faire après les fonctionnalités. Pistes : thème Streamlit personnalisé (`.streamlit/config.toml` : couleurs, police), en-tête soigné, cartes pour les indicateurs, matrice plus graphique, mise en page par onglets (Import · Risques · Matrice · Rapport). Garder l'avertissement « un professionnel valide » bien visible.
- L'utilisateur n'est pas encore professionnel du risque : l'outil lui servira pendant ses études. Expliquer les notions métier (probabilité, impact, appétence au risque…) quand elles apparaissent.
- [x] Test manuel de l'utilisateur dans l'appli : OK (« parfait pour un début »).
- [x] Code sur GitHub : dépôt **public** (depuis le 29/11/2026) https://github.com/corentinC79-dot/ai-risk-intelligence (branche `main`). Identité git du dépôt : `corentinC79-dot` + e-mail anonyme GitHub (noreply). Connexion via `gh` (déjà faite). Pour sauvegarder : commit puis `git push`.

- [x] **Démo en ligne** (29/11/2026) : https://ai-risk-intelligence.streamlit.app (Streamlit Community Cloud, compte de l'utilisateur, déploiement automatique à chaque `git push` sur `main`). Vérifiée en ligne : exemple AXA (26 risques, 26/26 vérifiés), veille (40 articles), rapport PDF + Excel + sauvegarde générés sans erreur.
- [x] Dépôt GitHub rendu **public** à la demande de l'utilisateur (historique vérifié : aucune clé, aucun PDF).
- **Critères de réussite atteints** : démo en ligne ✅, code sur GitHub ✅, README avec la méthode ✅, tests sur 2 rapports réels ✅ (AXA, Société Générale ; un 3e rapport serait un plus).
- [x] **Refonte UI/UX** (29/11/2026, demande : « site professionnel et ergonomique ») : `app.py` = `st.navigation` (sections Analyse / Approfondir / Livrables / Démarrer, icônes Material) + `st.logo` (`assets/logo.svg`, `assets/icone.svg`) + panneau « analyse en cours » ; `vues.py` = 9 pages (Vue d'ensemble, Registre maître-détail avec `st.dataframe` sélection de ligne, Matrice + éditeur de notes, Questions, Veille, Comparaison, Rapports, Nouvelle analyse guidée en 3 étapes avec `st.status`, Méthode & glossaire) ; `ui.py` = design system (police Inter, en-têtes de page avec puces, grille de KPI responsive 2 colonnes sur mobile, badges de criticité, citations, matrice compacte avec nombre par case) ; `etat.py` = état partagé (exemple AXA chargé par défaut, notes de l'analyste dans `st.session_state["notes"]` → persistance entre pages). `config.toml` : `toolbarMode = "minimal"`.
  - Vérifié : 9 pages sans erreur (mode test), import PDF, rapport, veille ; visuel ordinateur et mobile ; note corrigée sur la Matrice → reprise sur la Vue d'ensemble.
  - Note technique : après modification d'un module importé (ui.py, vues.py…), redémarrer le serveur local pour voir le changement.
- [x] **Retour utilisateur LVMH (01/12/2026)** : « un seul risque trouvé ». Cause : le PDF importé était les « Documents financiers au 31 décembre 2025 » de LVMH (72 pages, comptes résumés), **pas l'URD** → aucun chapitre « Facteurs de risque ». Le moteur n'est pas en cause. Ajouts dans `vues.py` : message d'erreur explicite à l'import quand le chapitre n'est pas détecté (« ce n'est sans doute pas un URD » + où trouver l'URD), et avertissement sur la Vue d'ensemble quand une analyse de PDF donne moins de 5 risques (causes probables listées). À faire : tester le vrai URD LVMH (secteur luxe, hors banque/assurance) dès que l'utilisateur l'a téléchargé.
- [x] **Style « Ceovo » (01/12/2026)** : demande « un site beau comme Ceovo » (autre projet de l'utilisateur : `~/Ceovo`, Next.js + Tailwind, lu sans modification). Repris : fond crème `#f6f4ef`, cartes blanches bord `#e6e0d3` arrondi 16 px + ombre légère + bord doré au survol + apparition douce, **or** comme couleur de marque (`#9a6a12` → `#d4a64a`, boutons principaux en dégradé avec halo), police **Geist**, petits titres de carte en capitales dorées (`ui.titre_carte`), menu actif en « pastille » blanche avec icône dorée, logo doré (`assets/`). Couleurs de criticité adoucies (`criticite.py` : `#e5484d`, `#f29d5c`, `#f4d58d`, `#9fd3a6`, aussi utilisées par le PDF). Graphiques : or + violet (`ui.OR`, `ui.VIOLET`), fond transparent. Sélecteurs CSS Streamlit utilisés : `stSidebarNavLink[aria-current="page"]`, `stNavSectionHeader`, `stLayoutWrapper > stVerticalBlock` (conteneurs à bordure).
