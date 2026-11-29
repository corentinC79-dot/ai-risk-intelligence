# 🛡️ AI Risk Intelligence

**Cartographie des risques d'une entreprise à partir de son rapport annuel public — 100 % gratuite, chaque risque justifié par un extrait vérifié.**

L'outil lit le chapitre « Facteurs de risque » d'un document d'enregistrement universel (URD), identifie les risques **financiers, opérationnels et réglementaires**, les relie aux référentiels (COSO, ISO 31000, Bâle III, Solvabilité II, DORA, AI Act), propose une **matrice de criticité**, surveille l'**actualité** et produit un **rapport PDF** et un **registre Excel**.

### 👉 [Essayer la démo en ligne](https://ai-risk-intelligence.streamlit.app) — gratuit, sans inscription

> ⚠️ **Outil d'aide à l'analyse.** Il assiste, un professionnel valide. Données publiques uniquement.

---

## Fonctionnalités

Navigation latérale en quatre sections, conçue comme un outil professionnel :

| Section | Page | Ce qu'elle fait |
|---|---|---|
| **Analyse** | 📊 Vue d'ensemble | Indicateurs clés, synthèse automatique, mini-matrice, risques prioritaires, répartition par catégorie |
| | 📋 Registre des risques | Tableau filtrable : clic sur une ligne → **fiche détaillée** avec l'extrait cité et sa page |
| | 🧭 Matrice de criticité | Matrice 4×4 et notes probabilité × impact **modifiables par l'analyste** (prises en compte partout) |
| **Approfondir** | 🔍 Questions au document | Recherche dans le texte : la réponse est **toujours un passage exact**, avec sa page |
| | 📰 Veille & signaux faibles | Actualité gratuite (Google Actualités) classée par thème de risque et reliée aux risques du rapport |
| | ⚖️ Comparaison | Profil de risque de deux entreprises côte à côte |
| **Livrables** | ⬇️ Rapports & exports | Rapport PDF, registre Excel, sauvegarde de l'analyse |
| **Démarrer** | ➕ Nouvelle analyse | Exemples, import guidé d'un rapport PDF en 3 étapes, réouverture d'une sauvegarde |
| | 📖 Méthode & glossaire | Méthode, règles de notation, référentiels et notions clés |

Interface responsive (ordinateur et téléphone), sans inscription.

Deux analyses d'exemple (AXA et Société Générale, URD 2025) sont **déjà chargées** : on peut explorer l'outil en un clic, sans rien télécharger.

---

## La méthode

### 1. Ciblage
L'outil repère automatiquement le chapitre « Facteurs de risque » : c'est là que l'entreprise décrit elle-même ses principaux risques, classés par importance (obligation du règlement européen « Prospectus » 2017/1129, art. 16).

### 2. Identification (moteur gratuit, sans IA)
Dans un URD, chaque facteur de risque a un **intitulé en gras**, suivi d'un paragraphe explicatif. Le moteur :
- repère ces intitulés grâce à la police du PDF ;
- ignore les en-têtes de page et les titres de section ;
- classe chaque risque (financier / opérationnel / réglementaire) avec des listes de mots-clés, en donnant plus de poids au titre de la rubrique ;
- détecte le type d'entité (assureur ou banque) pour citer **Solvabilité II** ou **Bâle III**.

### 3. Règle de preuve et vérification
Chaque risque est appuyé par un **extrait du document** et son numéro de page. Un module indépendant recherche chaque extrait dans le texte du PDF, avec une comparaison insensible à la mise en page (espaces, retours à la ligne, apostrophes, mots coupés).
- Extrait retrouvé → risque retenu (✅), page corrigée si besoin (🔁).
- Extrait introuvable → risque **écarté** et listé à part (❌). *Pas d'extrait, pas de risque.*

### 4. Notation explicable
Point de départ : probabilité 2 × impact 2, car un URD ne présente que des risques jugés significatifs. Puis des règles lisibles ajustent les notes :
- **Probabilité** : +1 si le texte évoque un risque déjà matérialisé ou en cours, +1 si le risque est présenté en premier dans sa rubrique, −1 s'il est peu développé.
- **Impact** : +1 si l'intitulé vise au moins 3 dimensions (résultats, solvabilité, liquidité…), +1 pour un vocabulaire d'intensité (« significatif », « majeur »…), +1 si la solvabilité ou la continuité sont menacées.

**Criticité = probabilité × impact** : 🟩 1-3 faible · 🟨 4-6 modérée · 🟧 8-9 élevée · 🟥 12-16 critique. À score égal, l'impact le plus fort passe devant.

Chaque note affiche **les règles qui l'ont produite**, et l'analyste peut la corriger. Les rapports indiquent alors la note d'origine et la note ajustée.

### 5. IA en option
Un moteur d'analyse et une synthèse rédigés par l'IA Claude existent aussi, avec les mêmes règles de preuve et de vérification. Ils n'apparaissent **que si une clé API est configurée**. Ils sont payants et **jamais nécessaires**.

---

## Résultats sur des rapports réels (moteur gratuit)

| Rapport | Pages analysées | Risques retenus | Extraits vérifiés | Critiques / élevés / modérés | Durée |
|---|---|---|---|---|---|
| AXA — URD 2025 (assureur) | 298 à 349 | 26 | **26 / 26** | 3 / 6 / 17 | ~5 s |
| Société Générale — URD 2025 (banque) | 167 à 179 | 24 | **24 / 24** | 3 / 3 / 18 | ~2 s |

À titre de comparaison, la version IA (Claude) avait identifié 25 risques sur AXA, avec 25/25 extraits vérifiés, pour environ 1,14 $ et 2 minutes.

---

## Installation

Prérequis : Python 3.11 ou plus récent.

```bash
git clone https://github.com/corentinC79-dot/ai-risk-intelligence.git
cd ai-risk-intelligence
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/streamlit run app.py
```

L'appli s'ouvre dans le navigateur. **Aucune clé ni aucun compte n'est nécessaire.**

*Option IA (payante)* : copier `.env.example` en `.env` et y mettre une clé `ANTHROPIC_API_KEY`.

## Tests

Tous les tests sont gratuits et fonctionnent sans internet ni PDF réel :

```bash
.venv/bin/python tests/test_verification.py   # vérification des extraits (8 cas pièges)
.venv/bin/python tests/test_criticite.py      # calcul de la criticité (20 tests)
.venv/bin/python tests/test_rapport_pdf.py    # rapport PDF (23 tests)
.venv/bin/python tests/test_gratuit.py        # moteur gratuit, recherche, signaux, exports (21 tests)
```

## Structure du code

```
app.py              point d'entrée : navigation et panneau « analyse en cours »
vues.py             les pages de l'appli
ui.py               design : styles, cartes, badges, matrice
etat.py             analyse en cours et notes de l'analyste (partagées entre les pages)
assets/             logo
lecture_pdf.py      lecture du PDF page par page, détection du chapitre des risques
moteur_regles.py    moteur d'analyse gratuit (intitulés en gras, catégories, notation)
verification.py     vérification des extraits dans le PDF (anti-invention)
criticite.py        score, niveaux et matrice de criticité
synthese_regles.py  synthèse automatique du rapport (gratuite)
recherche.py        moteur de recherche BM25 (onglet Questions)
signaux.py          veille d'actualité et signaux faibles (flux RSS gratuits)
rapport_pdf.py      mise en page du rapport PDF
exports.py          registre Excel, sauvegarde / réouverture d'une analyse
glossaire.py        référentiels et notions clés
prompts.py, analyse.py, synthese.py   option IA (Claude)
exemples/           analyses d'exemple pré-calculées (AXA, Société Générale)
tests/              tests automatiques
```

## Limites

- Le moteur gratuit repose sur la **mise en forme** des URD (intitulés en gras). Un rapport mis en page autrement peut donner moins de risques : la plage de pages et le moteur IA restent alors des alternatives.
- Les notes sont des **propositions** : elles ne remplacent pas le jugement d'un professionnel, qui connaît les dispositifs de maîtrise internes.
- Les pages scannées, en image, ne sont pas lisibles.
- La veille d'actualité se fonde sur les **titres** des articles, avec des mots-clés : elle signale des pistes, pas des certitudes.

## Feuille de route

- [x] V1 — import PDF et risques sourcés
- [x] V2 — matrice de criticité
- [x] V3 — rapport exportable (PDF, Excel)
- [x] V4 — questions au document (recherche sourcée)
- [x] V5 — signaux faibles dans l'actualité
- [x] Mise en ligne de la démo : https://ai-risk-intelligence.streamlit.app (Streamlit Community Cloud, gratuit)

---

*Projet personnel d'un futur étudiant en gestion des risques et conformité. Code écrit avec l'assistance de Claude Code.*
