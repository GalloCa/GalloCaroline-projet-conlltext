import xml.etree.ElementTree as ET # built-in python
from pathlib import Path
from lxml import etree


# TEST FONCTION 
def import_from(file_path, format):
    """"""
    # pour format txt
    if format == ".txt":
        try:
            with open(file_path, 'r', encoding="utf-8") as f:
                sentences = [
                    line.strip()
                    for line in f
                    if line.strip() and not line.strip().startswith(("<doc" , "</doc"))
                ]
            return print(f"{sentences}")
        except FileNotFoundError:
            print(f"Fichier .txt non trouvé")

    # pour format TEI 
    if format == ".tei":
        try:
            tree= ET.parse(file_path)
            root = tree.getroot()
            ns = {"tei" : "http://www.tei-c.org/ns/1.0"}
            sentences = []
            for seg in root.findall(".//tei:body//tei:annotationBlock/tei:u/tei:seg", ns):
                text = "".join(seg.itertext()).strip()
                if text and text != "_":
                    sentences.append(text)
            return sentences

        except FileNotFoundError:
           print(f"fichier .tei non trouvé")



# lxml version 

def import_from_lxml(file_path, format):
    """"""
    # pour format txt
    if format == ".txt":
        try:
            with open(file_path, 'r', encoding="utf-8") as f:
                sentences = [
                    line.strip()
                    for line in f
                    if line.strip() and not line.strip().startswith(("<doc" , "</doc"))
                ]
            return print(f"{sentences}")
        except FileNotFoundError:
            print(f"Fichier .txt non trouvé")

    # pour format TEI 
    if format == ".tei":
        try:
            with open(file_path, 'rb') as f:
                tree = etree.parse(f)
            ns = {"tei" : "http://www.tei-c.org/ns/1.0"}
            segs = tree.xpath("//tei:seg", namespaces=ns)

            for seg in segs:
                print(seg.text)

        except FileNotFoundError:
           print(f"fichier .tei non trouvé")


# --------------------------------------------           
# test 
# dossier_rf = Path("projet-conll/input/RadioFrance")
# dossier_ofrom = Path("projet-conll/input/OFROM")

# for fichier in dossier_rf.glob("*.txt"):
#     print(f"test : {fichier.name}")
#     test = import_from(fichier, format=".txt")

# for fichier in dossier_ofrom.glob("*.tei"):
#     print(f"test : {fichier.name}")
#     test = import_from(fichier, format=".tei")

# path_rf = "projet-conll/input/RadioFrance/RF_franceculture_1-5-1870-1914-la-republique-s-enracine-1986712.txt"
# test = import_from(path_rf, format=".txt")

dossier_ofrom = Path("projet-conll/input/OFROM")
for fichier in dossier_ofrom.glob("*.tei"):
     print(f"test : {fichier.name}")
     test = import_from_lxml(fichier, format=".tei")

    