"""
Module run : script principal d'exécution du projet.
Charge l'annotateur StanzaAnnotator et le dictionnaire de régularisation des
lemmes (shelve dans data/), importe les corpus d'entrée aux formats OFROM-TEI
(input/OFROM/*.tei) et Radio France (input/RadioFrance/*.txt) via
ConllText.importFrom(), exporte chaque document annoté au format CoNLL-U dans
output/, et génère un fichier CSV récapitulatif des métadonnées de niveau
document (output/metadata_documents.csv).
"""

import csv
from pathlib import Path
from Annotator import StanzaAnnotator
from ConllText import ConllText


if __name__ == "__main__":
    # Définition des répertoires et du chemin vers le dictionnaire shelve
    BASE_DIR = Path(__file__).resolve().parent
    shelve_path = str(BASE_DIR  /"data" / "lexik_shelve")
    output_dir = BASE_DIR / "output"
    output_dir.mkdir(parents=True, exist_ok=True)

    # Initialisation unique du pipeline Stanza et liaison du dictionnaire de lemmes
    annotator = StanzaAnnotator(language="fr")
    # annotator.lexique_shelve_path = shelve_path

    # Liste accumulant les dictionnaires de métadonnées document pour l'export CSV
    docs_metadata = []

    # Traitement des fichiers OFROM-TEI
    ofrom_input = BASE_DIR / "input" / "OFROM"
    if ofrom_input.exists():
        for tei_file in sorted(ofrom_input.glob("*.tei")):
            try :
                ofrom_doc = ConllText.importFrom(tei_file, format="OFROM-TEI", annotator=annotator) 
                output_path = output_dir / f"{tei_file.stem}.conllu"
                with open(output_path, mode="w", encoding="utf-8")  as f:
                    f.write(ofrom_doc.to_conllu())
            except (ValueError, OSError) as e:
                print(f"[ERREUR] {tei_file.name} ignoré : {e}")
                continue
            docs_metadata.append(ofrom_doc.metadata_doc)
            print(f"Fichier OFROM traité dans : {output_path.name}")

    
    # Traitement des fichiers Radio France 
    rf_input = BASE_DIR / "input" / "RadioFrance"
    if rf_input.exists():
        for rf_file in sorted(rf_input.glob("*.txt")):
            rf_doc = ConllText.importFrom(rf_file, format="RadioFrance", annotator=annotator) 
            output_path = output_dir / f"{rf_file.stem}.conllu"
            with open(output_path, mode="w", encoding="utf-8") as f:
                f.write(rf_doc.to_conllu())
            docs_metadata.append(rf_doc.metadata_doc)
            print(f"Fichier Radio France traité dans : {output_path.name}")
    
    # Export CSV
    if docs_metadata:
        csv_path = output_dir / "metadata_documents.csv"
        # Union de toutes les clés existantes en préservant l'ordre d'apparition
        fieldnames = []
        for meta in docs_metadata:
            for key in meta.keys():
                if key not in fieldnames:
                    fieldnames.append(key)
        with open(csv_path, mode="w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter="\t", restval="NR")
            writer.writeheader()
            writer.writerows(docs_metadata)