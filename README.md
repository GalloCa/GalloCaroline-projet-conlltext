# Projet Programmation Python — Conversion de corpus oraux vers le format Lexicoscope

**Master 2 IdL – Semestre 1 – 2026-2027**  
Conversion des corpus oraux **OFROM-TEI** et **Radio France** vers le format CoNLL-U / Lexicoscope via les classes `ConllText` et `Annotator`.

---

## 1. Architecture du projet

```text
projet-conll/
├── requirements.txt        # Dépendances Python du projet
├── Annotator.py            # Classe mère Annotator + sous-classes StanzaAnnotator et SpacyAnnotator
├── ConllText.py            # Gestion du document, import OFROM-TEI / Radio France, export CoNLL-U
├── run.py                  # Script principal d'exécution par lot sur input/ -> output/
├── README.md               # Documentation du projet
├── IA_log.txt                  # Historique complet des interactions avec le LLM (.txt)
├── .gitignore              # Exclusion des bases lexicales volumineuses (.tsv, lexik_shelve*)
├── data/
│   └── build_lexique.py    # Script de construction de la base shelve à partir de LeXiK
├── input/
│   ├── OFROM/              # Fichiers sources OFROM au format .tei
│   └── RadioFrance/        # Fichiers sources Radio France au format .txt
└── output/
    ├── *.conllu            # Fichiers annotés au format CoNLL-U / Lexicoscope
    └── metadata_documents.csv  # Métadonnées de niveau document (format tabulé)
```

>Note : Les fichiers volumineux `data/*.tsv` et `data/lexik_shelve*` sont ignorés par Git via `.gitignore` pour ne pas alourdir le dépôt.

---

## 2. Ce qui a été fait

- **Prétraitement et annotation (`Annotator.py`)** : 
    - Normalisation Unicode (`NFC`) et typographique (espaces, apostrophes, tirets, guillemets) en    1-pour-1 pour préserver les *offsets*.

    - Masquage des balises XML/HTML (`strip_markup`) par un nombre équivalent d'espaces afin de conserver les positions exactes des caractères.

    - Encapsulation de Stanza (`StanzaAnnotator`) et spaCy (`SpacyAnnotator`) en héritant de `Annotator`.

    - Implémentation de la méthode `post_process_lemma(sentences)` pour régulariser les lemmes probablement hallucinés par Stanza à l'aide d'un hash persistant `shelve` construit depuis **LeXiK**. *Attention : cette méthode n'a pas été testée.*



- **Importation, métadonnées et export (`ConllText.py`)** :
    - Ajout de la méthode de classe `ConllText.importFrom(filepath, format, annotator, tei_toks)` gérant les formats `'OFROM-TEI'` et `'RadioFrance'`.

    - Extraction des métadonnées de niveau document (`metadata_doc`) et de niveau phrase (`metadata_sent` : locuteur, âge, sexe, métier, timing, etc., alignées dans une liste parallèle à `_sentences`).

    - Export au format CoNLL-U / Lexicoscope à 10 colonnes séparées par des tabulations (`to_conllu()`), avec les métadonnées de phrase en commentaires (`#sent_id`, `#Timing`, `#Loc`, etc.). Les informations de locuteur et d'alignement temporel ne sont pas dupliquées dans le champ `MISC` des tokens.   
    
- **Exécution par lot (`run.py`)** :
    - Traitement automatique des dossiers `input/OFROM/*.tei` et `input/RadioFrance/*.txt`.
    - Export des fichiers `.conllu` dans `output/` et génération d'un fichier CSV tabulé récapitulant les métadonnées de niveau document (`output/metadata_documents.csv`).

---

## 3. Choix effectués

- **Traitement minimal pour Radio France** : aucune information d'alignement temporel ni de locuteur n'étant présente dans les fichiers texte sources, ces champs sont renseignés à `"NR"`. Le téléchargement du fichier audio `.mp3` et l'alignement temporel / diarisation (en bonus) n'ont pas été implémentés.

- **Régularisation des lemmes et dictionnaire `shelve`** : La régularisation des lemmes dans `Annotator.py` s'appuie sur un hash persistant `shelve` (`data/lexik_shelve*`) construit à partir du lexique **LeXiK** (`data/lexik_formes_mots.tsv`) via le script `data/build_lexique.py`.

    * **Version tronquée dans le rendu :** Pour respecter la limite de poids de l'archive `.zip` et éviter de versionner des fichiers binaires lourds sur Git, le fichier source `.tsv` et la base `shelve` complète sont exclus via `.gitignore`. Seule une **version tronquée** (limitée aux 10 000 premières entrées via le paramètre `max_lines` de `build_dict_lexik`) est incluse dans le dossier `data/`.
    * **Régénérer la base complète :** Placer `lexik_formes_mots.tsv` dans `data/`, retirer ou augmenter le paramètre `max_lines` dans `data/build_lexique.py`, puis lancer :
```bash
python data/build_lexique.py
 ```
- **Gestion de `SpaceAfter` avec Stanza** : plutôt que de se fier uniquement à `token.misc` (parfois vide en mode `tokenize` seul), l'espace après chaque token est déduit directement de la différence entre les offsets (`start_char` / `end_char`) sur le texte prétraité.

- **Option `tei_toks`** : dans `importFrom()` pour `OFROM-TEI`, un booléen `tei_toks` permet de choisir entre la réutilisation des tokens déjà présents dans `<spanGrp>` et une re-tokenisation par `Annotator` sans re-segmenter (`no_seg=True`).

---

## 4. Installation et exécution 

### Prérequis

- Python 3.12+

- Dépendances : `stanza`, `spacy`, `lxml`, `regex`

- Modèle spaCy français (si utilisation de `SpacyAnnotator`) : `python -m spacy download fr_core_news_sm`

### Etapes

1. **Installation des dépendances (`requirements.txt`)** : 
```bash
pip install -r requirements.txt
```
Si utilisation de `SpacyAnnotator`, téléchargement du modèle français :
```bash
python -m spacy download fr_core_news_sm
```

2. **Générer la base shelve (optionnel si déjà présente dans `data/`)** : 

    - Télécharger la base lexicale sur [LeXiK](https://lexique.lectura.world/lexik).

    - Placer `lexik_formes_mots.tsv` dans `data/`.

    - Lancer :
```bash
python data/build_lexique.py
```

3. **Lancer la conversion** : 
```bash
python run.py
```

Les fichiers `.conllu` et `metadata_documents.csv` seront générés dans `output/`.

---

## 5. Outils employés

- **Bibliothèques Python** : `stanza`, `spacy`, `lxml.etree`, `shelve`, `dbm`, `csv`, `re`, `regex`, `unicodedata`, `pathlib`, `collections`.

- **Ressource lexicale** : LeXiK (`lexik_formes_mots.tsv`).   

- **Environnement** : VS Code, Git / GitHub.

---

## 6. Utilisation de l'IA 

- Aider à déboguer `ConllText.importFrom()` (parsing XML OFROM-TEI avec `lxml`, lecture des balises `<doc>` Radio France).

- Explication de la structure du script `build_lexique.py` et implémentation de la méthode `post_process_lemma()` avec `shelve`.

- Relire le code (détection de bugs, harmonisation des clés de dictionnaires, docstrings et commentaires).

---

## 7. Améliorations possibles

- Alignement temporel Radio France : implémenter en bonus le téléchargement du `.mp3` à partir de l'URL de la balise `<doc>` puis l'alignement forcé / la diarisation automatique.

- Correspondance des étiquettes POS (LeXiK → UPOS) : affiner le mapping entre les catégories grammaticales de LeXiK (ex. `NOM`, `VER`) et les étiquettes UPOS de Stanza (`NOUN`, `VERB`) pour améliorer la sélection du lemme dans `post_process_lemma()`.

- Prise en compte des formes spéciales et multimots : intégrer également `lexik_formes_speciaux.tsv` et `lexik_formes_multimots.tsv` lors de la construction de la base shelve.