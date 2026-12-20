"""
Module ConllText : définit la classe ConllText, qui représente un document
annoté (phrases tokenisées, métadonnées de niveau document et de niveau phrase),
gère l'importation de corpus oraux aux formats OFROM-TEI et Radio France via
importFrom(), l'indexation/concaténation des textes et l'export au format
CoNLL-U / Lexicoscope (to_conllu).
Ce module est importé par run.py ; il ne se lance pas tout seul.
"""

import os
import re
import regex
from lxml import etree

class ConllText():
    """
    Un objet qui représente un document segmenté, tokenisé et annoté au format CoNLL-U / Lexicoscope.

    Propriétés publiques :
        raw_text  : texte brut du document (str) en lecture / écriture ;
                    son setter déclenche la segmentation et la tokenisation
        nb_texts  : nombre de phrases du document (int) en lecture seule
        nb_toks   : nombre total de tokens du document (int) en lecture seule
        sentences : liste des phrases tokenisées (list[list[dict]]) en lecture seule

    Méthodes publiques :
        importFrom : (@classmethod) reçoit un chemin de fichier (filepath), un format
                     ("OFROM-TEI" ou "RadioFrance"), un annotateur optionnel (annotator) et
                     un booléen tei_toks (False par défaut) ; importe les phrases et les
                     métadonnées (document + phrases), lance l'annotation et la régularisation
                     des lemmes, puis renvoie l'instance ConllText
        to_conllu  : ne reçoit rien ; renvoie le document complet au format CoNLL-U (str)
                     avec les métadonnées de phrase en commentaires et les 10 colonnes
                     tabulées par token
        __getitem__: reçoit un index ou un slice ; renvoie la phrase correspondante sous la
                     forme (tokens, text) ou une liste de ces tuples
        __add__    : reçoit un autre objet ConllText ; renvoie un nouveau ConllText concaténé
                     en décalant les offsets et en fusionnant les métadonnées
        __str__    : ne reçoit rien ; renvoie la représentation CoNLL-U via to_conllu()
        __repr__   : ne reçoit rien ; renvoie un résumé affichant le nombre de phrases,
                     le nombre de tokens et le texte brut phrase par phrase

    Attributs privés :
        _raw_text  : liste des phrases brutes (list[str])
        _sentences : liste des phrases structurées (list[list[dict]])

    """

    fr_token_regex=r"""
        \w+(?=-(?:je|tu|ils?|elles?|on|nous|vous|moi|toi|leur|le|ce|ci|là)\b)| # mot précédant un pronom clitique
        [\w\-]+'?| # mot comportant éventuellement des tirets et se terminant éventuellement par une ellision
        \S # caractère différent d'un espace
         """
    fr_token_re=re.compile(fr_token_regex,flags=re.X)

    def __init__(self, text, annotator=None):
        self.annotator = annotator
        self.metadata_doc = {}
        self.metadata_sent = []
        self.raw_text = text
     
    @property
    def raw_text(self):
        """Retourne la liste des phrases brutes du document."""
        return self._raw_text
    
    @raw_text.setter
    def raw_text(self, text):
        """
        Segmente, tokenise (et annote si un annotateur est fourni) 
        le texte brut pour alimenter _sentences, _raw_text et metadata_sent.
        """
        if not text:
            self._sentences, self._raw_text = [], []
            self.metadata_sent = []
            return
        
        if self.annotator is not None :
            self._sentences, self._raw_text = self.annotator.segmenter(text)
            self.annotator.annotator(self._sentences)
            if hasattr(self.annotator, "post_process_lemma") :
                self.annotator.post_process_lemma(self._sentences)
        else:
            self._sentences, self._raw_text = ConllText._default_segmentor(text)

        self.metadata_sent = [{"sent_id" : str(i + 1)} for i in range(len(self._sentences))]
        
    @property
    def nb_texts(self):
        """Retourne le nombre total de phrases du document (int)."""
        return len(self._sentences)
    
    @property
    def nb_toks(self):
        """Retourne le nombre total de tokens présents dans le document (int)."""
        return sum(len(sent) for sent in self._sentences)
    
    @property
    def sentences(self):
        """Retourne la liste des phrases structurées sous forme de listes de dictionnaires de tokens."""
        return self._sentences

    @staticmethod  
    def _default_segmentor(text, token_re=fr_token_re):
        """Segmente et tokenise un texte brut par expressions régulières (sans modèle externe), en calculant les offsets et SpaceAfter."""
        raw_sentences =[]
        sentences = []
        sentence_offset = 0
        for sentence in regex.split(r"(?<=[?!.;:])(?= +\p{Lu})|(?=\n)",text):
            if not sentence.strip():
                continue
            raw_sentences.append(sentence)
            tokens = []
            for i, m in enumerate(token_re.finditer(sentence)):
                token = {
                        "ID" : i + 1, 
                        "FORM" : m.group(0),
                        "Offset" : (sentence_offset + m.start(0), sentence_offset + m.end()),
                        "SpaceAfter" : "Yes" if sentence[m.end(0):].startswith(" ") else "No"                       
                }
                tokens.append(token)
            sentences.append(tokens)
            sentence_offset += len(sentence)
        return sentences, raw_sentences
    
    def __str__(self):
        """Rédéfinit la sortie print"""
        return self.to_conllu()
 
    def __getitem__(self,i):
        """Rend l'objet ConllText itérable et indexable avec la notation crochet/slice (en lecture)"""
        if isinstance(i, slice):
            return list(zip(self._sentences[i], self._raw_text[i]))
        return (self._sentences[i], self._raw_text[i])
        
    def __add__(self, other):
        """Concatène deux instances de ConllText en fusionnant les métadonnées 
        et en décalant les offsets du second document.
        """
        if not isinstance(other, ConllText):
            raise NotImplementedError
        
        t = ConllText.__new__(ConllText)
        t.annotator = self.annotator
        t.metadata_doc = {**self.metadata_doc, **other.metadata_doc}
        t._raw_text = self._raw_text + other._raw_text
        t._sentences = [
                        [tok.copy() for tok in sent]
                        for sent in self._sentences
                        ]
        t.metadata_sent = [m.copy() for m in self.metadata_sent] + [m.copy() for m in other.metadata_sent]
        
        offset_global = self._sentences[-1][-1]["Offset"][-1] if self._sentences and self._sentences[-1] else 0
        
        for sentence in other._sentences:
            sent2 = []
            for token in sentence :
                tok2 = token.copy()
                if "Offset" in tok2 and tok2["Offset"] is not None :
                    tok2["Offset"] = (
                                token["Offset"][0] + offset_global,
                                token["Offset"][1] + offset_global)
                
                sent2.append(tok2)
            t._sentences.append(sent2)

        return t
    
    def __repr__(self):
        """Affiche le nombre de phrases, le nombre de tokens et le texte brut phrase par phrase"""
        nb_sent = len(self._sentences)
        nb_toks = self.nb_toks

        lines = []
        for sent in self._sentences :
            txt = " ".join(tok["FORM"] for tok in sent)
            lines.append(txt)
        aff_line = "\n".join(lines)
        return(
            f"Nb phrase = {nb_sent}, "
            f"Nb tokens = {nb_toks},\n"
            f"Texte : \n{aff_line}"
            )

    @classmethod
    def importFrom(cls, filepath, format, annotator=None, tei_toks=False):
        """
        Importe un document au format 'OFROM-TEI' ou 'RadioFrance', 
        extrait les métadonnées (document et phrases), lance l'annotation et régularise les lemmes.
        """
        # Création de l'instance
        objet = cls.__new__(cls)
        objet.annotator = annotator
        objet.metadata_doc = {}
        objet.metadata_sent = []
        objet._sentences = []
        objet._raw_text = []

        FORMATS = ("OFROM-TEI", "RadioFrance")
        if format not in FORMATS :
            raise ValueError(f"Format inconnu : {format!r} (attendu : {' ou '.join(FORMATS)})")

        # Lecture fichier OFROM-TEI
        if format == "OFROM-TEI":
            try: 
                with open(filepath, mode="rb") as f:
                    root = etree.parse(f).getroot()
            except etree.XMLSyntaxeError as e:
                raise ValueError(f"XML invalide dans {filepath} : {e}") from e
            
            TEI = "{http://www.tei-c.org/ns/1.0}"
            XML_ID = "{http://www.w3.org/XML/1998/namespace}id"

            timeline = {}
            speakers = {}
            blocks = []

            # Métadonnées niveau du document
            for elem in root.iter():
                tag = elem.tag

                if tag == f"{TEI}desc" and elem.getparent() is not None and elem.getparent().tag == f"{TEI}title":
                    if elem.text and elem.text.strip():
                        objet.metadata_doc["doc_id"] = elem.text.strip()

                elif tag == f"{TEI}note" and elem.getparent() is not None and elem.getparent().get("type") == "METADATA":
                    note_type = elem.get("type")
                    if note_type and elem.text:
                        objet.metadata_doc[note_type] = elem.text.strip()

                # <timeline> convertie en secondes 
                elif tag == f"{TEI}when":
                    w_id = elem.get(XML_ID)
                    if w_id:
                        timeline[w_id] = float(elem.get("interval", 0)) / 1000
                # Locuteurs : <listPerson>/<person>
                elif tag == f"{TEI}person":
                    xml_id = elem.get(XML_ID, "")
                    if not xml_id:
                        continue

                    notes = {}
                    loc_code = xml_id
                    for child in elem.iter():
                        if child.tag == f"{TEI}note":
                            ntype = child.get("type")
                            if ntype:
                                notes[ntype] = child.text.strip() if child.text else "NR"
                        elif child.tag == f"{TEI}alt":
                            code = child.get("type", "")
                            if code and "[" not in code:
                                loc_code = code

                    speakers[f"#{xml_id}"] = {
                        "Loc": loc_code,
                        "Occupation": notes.get("metier", "NR"),
                        "Age": notes.get("age", elem.get("age", "NR")),
                        "LieuNaissance": notes.get("pays", "NR"),
                        "NiveauEtudes": notes.get("niveau_socioeducatif", "NR"),
                        "Sexe": notes.get("sexe", "NR"),
                        "FrançaisLangMat": notes.get("langage", "NR")
                    }

                elif tag == f"{TEI}annotationBlock":
                    blocks.append(elem)

            id_doc = objet.metadata_doc.setdefault(
                "doc_id", os.path.splitext(os.path.basename(filepath))[0]
            )
            objet.metadata_doc["corpus"] = "OFROM"

            default_speaker = {
                "Loc": "NR", "Occupation": "NR", "Age": "NR",
                "LieuNaissance": "NR", "NiveauEtudes": "NR", "Sexe": "NR",
                "FrançaisLangMat": "NR"
            }

            # Tours de paroles <annotationBlocks> : <seg>
            index_sent = 1
            global_offset = 0

            for block in blocks:
                ana = block.get("ana", "")
                t1 = timeline.get((block.get("start") or "").lstrip("#"), 0.0)
                t2 = timeline.get((block.get("end") or "").lstrip("#"), 0.0)

                speaker_infos = speakers.get(ana) or {**default_speaker, "Loc": block.get("who") or "NR"}

                if len(block) == 0 or len(block[0]) == 0:
                    continue

                seg = block[0][0]
                if not seg.tag.endswith("seg"):
                    continue

                seg_text = "".join(seg.itertext()).strip()
                if not seg_text or seg_text == "_":
                    continue

                # Option A : réutilisation des tokens TEI dans <spanGrp>
                if tei_toks and len(block) > 1:
                    toks_str = [
                        "".join(span.itertext()).strip()
                        for span in block[1]
                        if "".join(span.itertext()).strip() and "".join(span.itertext()).strip() != "_"
                    ]

                    tokens = []
                    start_pos = 0
                    i = 1
                    for token in toks_str:
                        m = re.search(re.escape(token), seg_text[start_pos:])
                        if m:
                            tok = {
                                "ID": i,
                                "FORM": token,
                                "Offset": (global_offset + start_pos + m.start(), global_offset + start_pos + m.end()),
                                "SpaceAfter": "Yes" if seg_text[start_pos + m.end():start_pos + m.end() + 1] == " " else "No"
                            }
                            tokens.append(tok)
                            start_pos += m.end()
                            i += 1
                        else:
                            print(f"Problème : le token '{token}' ne correspond pas au segment '{seg_text}'")

                    if tokens:
                        objet._sentences.append(tokens)
                        objet._raw_text.append(seg_text)
                        objet.metadata_sent.append({
                            "sent_id": f"cefc-ofrom-{id_doc}-{index_sent}",
                            "Timing": f"{t1:.6f}-{t2:.6f}",
                            **speaker_infos
                        })
                        index_sent += 1
                        global_offset += len(seg_text) + 1

                # Option B : tokenisation par Annotator sans re-segmenter
                else:
                    if objet.annotator is not None:
                        tok_sents, raw_sents = objet.annotator.segmenter(seg_text, no_seg=True)
                    else:
                        tok_sents, raw_sents = ConllText._default_segmentor(seg_text)

                    for toks, r_sent in zip(tok_sents, raw_sents):
                        for tok in toks : 
                            start, end = tok["Offset"]
                            tok["Offset"] = (global_offset + start, global_offset + end) 
                        objet._sentences.append(toks)
                        objet._raw_text.append(r_sent)
                        objet.metadata_sent.append({
                            "sent_id": f"cefc-ofrom-{id_doc}-{index_sent}",
                            "Timing": f"{t1:.6f}-{t2:.6f}",
                            **speaker_infos
                        })
                        index_sent += 1
                    global_offset += len(seg_text) + 1
        
        # Lecture fichier Radio France          
        elif format == "RadioFrance" :
            lines_text = []
            objet.metadata_doc["corpus"] = "RadioFrance"

            with open(filepath, mode='r', encoding="utf-8") as f :
                for line in f : 
                    current_l = line.strip()
                    if not current_l : 
                        continue
                    # Récupération des attribus XML de la balise <doc ...>
                    if current_l.startswith("<doc "):
                        for attribut in re.finditer(r'(\w+)="([^"]*)"', current_l):
                            objet.metadata_doc[attribut.group(1)] = attribut.group(2)
                    # Ignore la balise fermante ; ne garde que le texte
                    elif not current_l.startswith("</doc") :
                        lines_text.append(current_l.lstrip(":").strip())
            
            id_doc = objet.metadata_doc.get(
                "id", os.path.splitext(os.path.basename(filepath))[0]
            )
            objet.metadata_doc.setdefault("doc_id", id_doc)

            full_text = "\n".join(lines_text)
            if objet.annotator is not None : 
                objet._sentences, objet._raw_text = objet.annotator.segmenter(full_text)
            else :
                objet._sentences, objet._raw_text = ConllText._default_segmentor(full_text)

            # Pas d'alignement temporel no locuteur -> "NR"
            objet.metadata_sent = [
                {
                "sent_id" : f"{id_doc}-{i}",
                "Timing": "NR",
                "Loc": "NR",
                "Occupation" : "NR",
                "Age": "NR",
                "LieuNaissance" : "NR",
                "NiveauEtudes" : "NR",
                "Sexe" : "NR",
                "FrançaisLangMat" : "NR",
                }
                for i in range(1, len(objet._sentences) + 1)
            ]
        # Annotation Stanza + régularisation des lemmes
        if objet.annotator is not None and objet._sentences:
            objet.annotator.annotator(objet._sentences)
            if hasattr(objet.annotator, "post_process_lemma"):
                objet.annotator.post_process_lemma(objet._sentences)

        return objet

    def to_conllu(self):
        """
        Exporte les phrases annotées et leurs métadonnées 
        au format CoNLL-U / Lexicoscope (10 colonnes séparées par des tabulations).
        """
        lines = []

        # Métadonnées de phrase 
        for i, sent in enumerate(self._sentences):
            s_meta = self.metadata_sent[i] if i < len(self.metadata_sent) else {"sent_id" : str(i+1)}
            if "sent_id" in s_meta:
                lines.append(f"#sent_id = {s_meta['sent_id']}")
            for key, val in s_meta.items():
                if key != "sent_id":
                    lines.append(f"#{key}={val}")

            for tok in sent:
                misc = "SpaceAfter=No" if tok.get("SpaceAfter") == "No" else "_"
                colums = [
                    str(tok.get("ID", "_")),
                    str(tok.get("FORM", "_")),
                    str(tok.get("LEMMA", "_")),
                    str(tok.get("UPOS", "_")),
                    "_",
                    str(tok.get("FEATS", "_")),
                    str(tok.get("HEAD", "_")),
                    str(tok.get("DEPREL", "_")),
                    "_",
                    misc
                ]
                lines.append("\t".join(colums))
            lines.append("")
                
        return "\n".join(lines) + "\n"