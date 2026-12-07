from pathlib import Path
from Annotator import StanzaAnnotator
from ConllText import ConllText


if __name__ == "__main__":
    BASE_DIR = Path(__file__).resolve().parent
    output_dir = BASE_DIR / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    
    annotator = StanzaAnnotator(language="fr")
    # lemma_dict = 

    # OFROM-TEI
    ofrom_input = BASE_DIR / "input" / "OFROM"
    if ofrom_input.exists():
        for tei_file in sorted(ofrom_input.glob("*.tei")):
            ofrom_doc = ConllText.importFrom(tei_file, format="OFROM-TEI", annotator=annotator) # lemma_dict=lemma_dict)
            output_path = output_dir / f"{tei_file.stem}.conllu"
            with open(output_path, mode="w", encoding="utf-8")  as f:
                f.write(ofrom_doc.to_conll())
            print(f"Fichier OFROM traité dans : {output_path.name}")


    # Radio France 
    rf_input = BASE_DIR / "input" / "RadioFrance"
    if rf_input.exists():
        for rf_file in sorted(rf_input.glob("*.txt")):
            rf_doc = ConllText.importFrom(rf_file, format="RadioFrance", annotator=annotator) #lemma_dict=lemma_dict)
            output_path = output_dir / f"{rf_file.stem}.conllu"
            with open(output_path, mode="w", encoding="utf-8") as f:
                f.write(rf_doc.to_conll())
            print(f"Fichier Radio France traité dans : {output_path.name}")