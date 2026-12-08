import os
import re
import regex
from lxml import etree

class ConllText():
    """
    Propriété publiques :
        raw_text : lecture / écriture 
        nb_texts : read only
        nb_toks : read only

    Méthodes publiques :
        to_conll

    Attributs privés :
        _raw_text 
        _sentences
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
        self.metadata_sent = {}
        self.raw_text = text
     
    @property
    def raw_text(self):
        return self._raw_text
    
    @raw_text.setter
    def raw_text(self, text):
        """
        segmentation + tokenization => alimente _sentences et _raw_text
        """
        if not text:
            self._sentences, self._raw_text = [], []
            self.metadata_sent = []
            return
        
        if self.annotator is not None :
            self._sentences, self._raw_text = self.annotator.annotate(text)
        else:
            self._sentences, self._raw_text = ConllText._default_segmentor(text)

        self.metadata_sent = [{"sent_id" : str(i + 1)} for i in range(len(self._sentences))]
        
    @property
    def nb_texts(self):
        return len(self._sentences)
    
    @property
    def nb_toks(self):
        return sum(len(sent) for sent in self._sentences)
    
    @property
    def sentences(self):
        return self._sentences

    @staticmethod  
    def _default_segmentor(text, token_re=fr_token_re):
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
    
 # On garde ou pas ? est ce que avec ajout à modifier ? 
    def __str__(self):
        """
        redéfini la sortie print
        """
        return self.to_conllu()
 
    def __getitem__(self,i):
        """
        rendre l'objet ConllText itérable et indexable avec la notation crochet/slice (en lecture). 
        On considérera que t[i] ramène la phrase numéro i, sous la forme d'un tuple (tokens,text) de structure (list[dict],str)
        """
        if isinstance(i, slice):
            return list(zip(self._sentences[i], self._raw_text[i]))
        return (self._sentences[i], self._raw_text[i])
        
    def __add__(self, other):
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
        """
        affiche une instance de  ConllText en affichant : le nombre de phrases, le nombre de tokens, puis le texte brut avec une phrase par ligne
        """
        nb_sent = len(self._sentences)
        nb_toks = self.nb_toks

        lines = []
        for sent in self._sentences :
            txt = " ".join(tok["form"] for tok in sent)
            lines.append(txt)
        aff_line = "\n".join(lines)
        return(
            f"Nb phrase = {nb_sent}, "
            f"Nb tokens = {nb_toks},\n"
            f"Texte : \n{aff_line}"
            )

    @classmethod
    def importFrom(cls, filepath, format, annotator=None, tei_toks=False):
        # création de l'instance
        objet = cls.__new__(cls)
        objet.annotator = annotator
        objet.metadata_doc = {}
        objet.metadata_sent = []
        objet._sentences = []
        objet._raw_text = []

        # lecture OFROM
        if format == "OFROM-TEI":
            with open(filepath, mode="rb") as f:
                root = etree.parse(f).getroot()

            TEI = "{http://www.tei-c.org/ns/1.0}"
            XML_ID = "{http://www.w3.org/XML/1998/namespace}id"

            timeline = {}
            speakers = {}
            blocks = []

            # méta doc
            for elem in root.iter():
                tag = elem.tag

                if tag == f"{TEI}desc" and elem.getparent() is not None and elem.getparent().tag == f"{TEI}title":
                    if elem.text and elem.text.strip():
                        objet.metadata_doc["doc_id"] = elem.text.strip()

                elif tag == f"{TEI}note" and elem.getparent() is not None and elem.getparent().get("type") == "METADATA":
                    note_type = elem.get("type")
                    if note_type and elem.text:
                        objet.metadata_doc[note_type] = elem.text.strip()

                # <timeline> traduit en seconde 
                elif tag == f"{TEI}when":
                    w_id = elem.get(XML_ID)
                    if w_id:
                        timeline[w_id] = float(elem.get("interval", 0)) / 1000
                # locuteur => <listPerson>/<person>
                elif tag == f"{TEI}person":
                    xml_id = elem.get(XML_ID, "")
                    if not xml_id:
                        continue

                    # <note> dans <noteGrp>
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

            # tours de paroles <annotationBlocks> => <seg>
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

                # option A => réutilisation des tokens tei dans <spanGrp>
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

                # option B : tokenisation par Annotator sans re-segmenter
                else:
                    if objet.annotator is not None:
                        tok_sents, raw_sents = objet.annotator.segmenter(seg_text, no_seg=True)
                    else:
                        tok_sents, raw_sents = ConllText._default_segmentor(seg_text)

                    for toks, r_sent in zip(tok_sents, raw_sents):
                        objet._sentences.append(toks)
                        objet._raw_text.append(r_sent)
                        objet.metadata_sent.append({
                            "sent_id": f"cefc-ofrom-{id_doc}-{index_sent}",
                            "Timing": f"{t1:.6f}-{t2:.6f}",
                            **speaker_infos
                        })
                        index_sent += 1
                    global_offset += len(seg_text) + 1

        if objet.annotator is not None and objet._sentences:
            objet.annotator.annotator(objet._sentences)

        return objet




    def to_conllu(self):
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
                
        return "\n".join(lines)