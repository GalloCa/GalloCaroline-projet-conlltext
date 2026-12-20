"""
Module build_lexique : script utilitaire de construction de la base lexicale
persistante (hash shelve) utilisée pour la régularisation des lemmes.
Lit un fichier TSV issu de LeXiK (ou Lexique.org), associe chaque forme
fléchie à la liste des couples (lemme, pos) triés par fréquence décroissante
et dédupliqués, stocke l'ensemble des lemmes valides sous la clé
'__ALL_LEMMAS__', et sauvegarde le tout dans data/lexik_shelve.
Ce script s'exécute ponctuellement en amont de run.py.
"""

import csv
import shelve
from collections import defaultdict
from pathlib import Path

def build_dict_lexik(tsv_path, shelve_path, max_lines=10000):
    """
    Lit le fichier TSV de LeXiK, trie les couples (lemme, pos) par fréquence
    décroissante pour chauque forme fléchie, et sauvegarde le tout avec shelve.
    max_lines lit les premières lignes du TSV pour créer un dictionnaire tronqué.
    """

    # Structure temporaire : form -> list de (freq, lemma, pos)
    raw_entries = defaultdict(list)
    all_lemmas = set()

    with open(tsv_path, mode="r", encoding="utf-8") as f :
        reader = csv.DictReader(f, delimiter = "\t")

        for i, row in enumerate(reader) : 
            if max_lines and i>= max_lines : 
                break

            form = (row.get("ortho") or row.get("form") or "").strip().lower()
            lemma = (row.get("lemme") or row.get("lemma") or "").strip().lower()
            pos = (row.get("cgram") or row.get("upos") or row.get("pos") or "").strip().lower()

            freq_str = (row.get("freq") or row.get("freqlemfilms2") or "0").replace(",", ".")
            try : 
                freq = float(freq_str)
            except ValueError:
                freq = 0.0

            if not form or not lemma :
                continue

            raw_entries[form].append((freq, lemma, pos))
            all_lemmas.add(lemma)

    # sauvegarde persistante avec shelve
    with shelve.open(shelve_path, flag = "n") as db :
        for form, candidats in raw_entries.items() :
            # tri par fréquence décrossante
            candidats.sort(key=lambda x: x[0], reverse=True)

            # Déduplication 
            seen = set()
            sorted_pairs = []
            for _, lem, p in candidats : 
                if (lem, p) not in seen : 
                    seen.add((lem, p))
                    sorted_pairs.append((lem, p))
            
            db[form] = sorted_pairs

        # Stockage de l'ensemble des lemmes valides pour la vérification 
        db["__ALL_LEMMAS__"] = all_lemmas
    print(f"Base shelve générée dans : {shelve_path} ({len(raw_entries)} formes)")

if __name__ == "__main__" : 
    BASE_DIR = Path(__file__).resolve().parent
    lexik_file = BASE_DIR / "lexik_formes_mots.tsv"
    shelve_file = BASE_DIR / "lexik_shelve"
    build_dict_lexik(str(lexik_file), str(shelve_file), max_lines=10000)

