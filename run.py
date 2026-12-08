import os
import csv
from pathlib import Path
from Annotator import StanzaAnnotator
# from ConllText import ConllText
from ConllText2 import ConllText


if __name__ == "__main__":
    BASE_DIR = Path(__file__).resolve().parent
    output_dir = BASE_DIR / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    annotator = StanzaAnnotator(language="fr")
    # lemma_dict = 

    docs_metadata = []

    # OFROM-TEI
    ofrom_input = BASE_DIR / "input" / "OFROM"
    if ofrom_input.exists():
        for tei_file in sorted(ofrom_input.glob("*.tei")):
            ofrom_doc = ConllText.importFrom(tei_file, format="OFROM-TEI", annotator=annotator) # lemma_dict=lemma_dict)
            output_path = output_dir / f"{tei_file.stem}.conllu"
            with open(output_path, mode="w", encoding="utf-8")  as f:
                f.write(ofrom_doc.to_conllu())
            docs_metadata.append(ofrom_doc.metadata_doc)
            print(f"Fichier OFROM traité dans : {output_path.name}")

    """
    # Radio France 
    rf_input = BASE_DIR / "input" / "RadioFrance"
    if rf_input.exists():
        for rf_file in sorted(rf_input.glob("*.txt")):
            rf_doc = ConllText.importFrom(rf_file, format="RadioFrance", annotator=annotator) #lemma_dict=lemma_dict)
            output_path = output_dir / f"{rf_file.stem}.conllu"
            with open(output_path, mode="w", encoding="utf-8") as f:
                f.write(rf_doc.to_conllu())
            print(f"Fichier Radio France traité dans : {output_path.name}")
    """
    if docs_metadata:
        csv_path = output_dir / "metadat_documents.csv"
        fieldnames = []
        for meta in docs_metadata:
            for key in meta.keys():
                if key not in fieldnames:
                    fieldnames.append(key)
        with open(csv_path, mode="w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter="\t", restval="NR")
            writer.writeheader()
            writer.writerows(docs_metadata)