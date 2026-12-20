from Annotator import StanzaAnnotator
from ConllText import ConllText

if __name__ == "__main__":
    annotator = StanzaAnnotator(language="fr")

    doc_tei = ConllText.importFrom("input/OFROM/ilcf21a15.tei", format="OFROM-TEI", annotator=annotator)

    print("métadonnée doc")
    print(doc_tei.metadata_doc)

    print("Nb phrase et toks")
    print(f"phrase = {doc_tei.nb_texts} | toks = {doc_tei.nb_toks}")

    print("meta phrase 1")
    print(doc_tei.metadata_sent[0])

    print("aperçu export")
    print("\n".join(doc_tei.to_conllu().splitlines()[:30]))