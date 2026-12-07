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

        self.metadata_sent = [{"sent_id" : str(i + 1) for i in range(len(self._sentences))}]
        
    @property
    def nb_texts(self):
        return len(self._sentences)
    
    @property
    def nb_toks(self):
        return sum(len(sent) for sent in self._sentences)
    
    @property
    def sentences(self):
        return self._sentences


    def to_conllu(self):
        lines = []

        # Métadonnées de document 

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
    def importFrom(cls, filepath, annotator=None):
        pass