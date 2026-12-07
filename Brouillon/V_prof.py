# nouvelle version avec unification de la segmentation et de la tokenisation
import re
import regex

class ConllText:
    """
        Propriétés publiques :
            raw_text : en lecture / écriture
            nb_sents : en lecture seule
            nb_toks : en lecture seule
        Méthodes publiques
            to_conll : renvoie une string correspondant à la structure conll-u

        Attributs privés:
            _raw_text:list[str] : la liste des phrases (str) avant tokenisation
            _sentences:list[list[dict]] : la liste des phrases après tokenisation. 
                    Les tokens sont des dictionnaires avec au minimum les clés "ID", "FORM", "Offset", "SpaceAfter"


    """

    # variable statique définissant la grammaire de tokenisation par défaut
    fr_token_regex=r"""
        \w+(?=-(?:je|tu|ils?|elles?|on|nous|vous|moi|toi|leur|le|ce|ci|là)\b)| # mot précédant un pronom clitique
        [\w\-]+'?| # mot comportant éventuellement des tirets et se terminant éventuellement par une ellision
        \S # caractère différent d'un espace
    """
    fr_token_re=re.compile(fr_token_regex,flags=re.X)

    def __init__(self, text, annotator1=None,annotator2=None):
        """
        text(str) : texte brut
        annotator1(Annotator) : objet de la classe Annotator qui fournit une méthode segmenter()
                    Fonction qui prend un texte et retourne
                    1/ une liste de phrases constituées d'une liste de tokens
                    chaque token étant un dict
                    2/ une liste de phrases sous forme de string
        annotator2(Annotator) : objet de la classe Annotator qui fournit une méthode annotator()
                    Fonction qui prend en entrée la list[list[dict]] issue de segmenter()
                    et renvoie le même type de liste, avec des attributs "LEMMA","UPOS","HEAD" et "DEPREL"
                    pour chaque tokens

        """
        self.segmenter = annotator1.segmenter if annotator1 else ConllText._default_segmenter
        self.raw_text = text # appel du setter de _raw_text

    @property
    def raw_text(self):
        return self._raw_text

    @raw_text.setter
    def raw_text(self,text:str):
        # ici on lance la segmentation et la tokenisation pour alimenter la 
        # propriété privée _sentences:list[list[dict]] ainsi que _raw_text:list[str]
        self._sentences,self._raw_text=self.segmenter(text)


    @property
    def nb_sents(self):
        """Nombre de phrases."""
        return len(self._sentences)

    @property
    def nb_toks(self):
        """Nombre total de tokens."""
        return sum(len(sentence) for sentence in self._sentences)

    @property
    def sentences(self):
        return self._sentences
    
    def to_conll(self):
        """
        Retourne le texte au FORMat CoNLL.
        Chaque phrase est précédée de son texte brut sous forme de commentaire.

        retour (str): le texte au format CoNLL
        """
        lines = []

        for i,sentence in enumerate(self._sentences):
            # Reconstruction de la phrase à partir des formes
            raw_sentence = self._raw_text[i]

            lines.append(f"# text = {raw_sentence}")

            for token in sentence:
                lines.append(
                    f"{token['ID']}\t{token['FORM']}\t{token['Offset']}"
                )

            lines.append("")

        return "\n".join(lines)

    # une méthode statique appartient à l'espace de nom de la classe 
    # mais ne porte pas sur une instance ni sur la classe
    @staticmethod 
    def _default_segmenter(text,token_re=fr_token_re):
        """
            Segmentation et tokenisation d'un texte 
            arg1 (str) : le texte à segmenter
            arg2 (regex) : la regex de tokenisation (par défaut, pour le français)
            
            retour (list[list[dict]],list[str]) : la liste des tokens, chaque token étant un dict avec les clés "FORM", "offset", "SpaceAfter")
        """
        
        sentences=[]
        raw_sentences=[]
        sentence_offset=0
        for sentence in regex.split(r"(?<=[?!.;:])(?= +\p{Lu})|(?=\n)",text):
            raw_sentences.append(sentence)
            tokens=[]
            for i,m in enumerate(token_re.finditer(sentence)):
                token = { 
                        "ID":i+1,
                        "FORM":m.group(0),
                        "Offset" : (sentence_offset+m.start(), sentence_offset+m.end()),
                        "SpaceAfter": "yes" if sentence[m.end():m.end()+1] in (" ","\n","\t") else "no"
                        }
                tokens.append(token)
            sentence_offset+=len(sentence)
            sentences.append(tokens)
    
        return sentences,raw_sentences

    def __getitem__(self,i):
        return (self._sentences[i], self._raw_text[i])

    def __add__(self,other):
        # on construit une nouvelle instance vide
        t=object.__new__(ConllText)
        # on prend le segmenter de self
        t.segmenter=self.segmenter
        # on concatène les deux listes de phrases
        t._raw_text=self._raw_text+other._raw_text
        # on recopie les phrases de self 
        t._sentences=self._sentences[:]
        # on récupère l'offset global du premier texte
        global_offset=t._sentences[-1][-1]["Offset"][-1]
        # on ajoute les phrases du second texte phrase par phrase
        for sentence in other._sentences:
            sentence2=[]
            # pour chaque phrase on crée des copies des tokens en modifiant l'offset
            for token in sentence:
                token2=token.copy()
                (begin, end)=token2["Offset"]
                token2["Offset"]=(begin + global_offset, end + global_offset)
                sentence2.append(token2)
            # on ajoute la phrase ainsi copiée
            t._sentences.append(sentence2)
        return t



t1=ConllText("C'est un petit texte d'exemple. Avec trois phrases. Ici la dernière   ")
t2=ConllText("Salut ! Ca va ? On est mardi")
t=t1+t2
print(t.to_conll())


# Deuxième version avec fusion du segmenter et tokenizer
import stanza
import spacy

class  Annotator:
    pass

class StanzaAnnotator(Annotator):

    def __init__(self,language):
        self.language=language
        self.segmenter_model= stanza.Pipeline(
            lang=language,
            processors="tokenize",
            tokenize_no_ssplit=False
        )

    def _load_complete_model(self):
        self.complete_model= stanza.Pipeline(
            lang=self.language,
            processors="pos,lemma,depparse",
        )

    def annotator(self,sentences):
        # ici il faut gérer sentences pour l'adapter à la pipeline de Stanza
        if not self.complete_model:
            self._load_complete_model()
        return self.complete_model(sentences)    

    def segmenter(text):
        """
        Segmente le texte en phrases, et les phrases en tokens.
        La variable stanza_pipeline doit être définie globalement.

        arg1 (str) : le texte à segmenter 
        Retour (list[list[dict]],list[str]): tuple contenant deux éléments
            1/ La liste des phrases contenant des listes de tokens. Chaque token est un dict avec les clés "ID", "FORM", "Offset" et "SpaceAfter".
            2/ la liste des phrases en texte brut
        """

        global stanza_pipeline
        doc = stanza_pipeline(sentence)

        # initialisation de tokenized_sentences et raw_sentences qui contiendront le résultat
        tokenized_sentences=[]
        raw_sentences=[]
        for sentence in doc.sentences:
            tokens=[]
            i=1
            # attention stanza différencie word et tok (pour les amalgames)
            for token in sentence.tokens:
                # print("Stanza token=",token)
                # print("Stanza token dict",dir(token))
                tok={
                    "ID":i,
                    "FORM":token.text,
                    "Offset" : (token.start_char,token.end_char),
                    "SpaceAfter": "Yes" if token.spaces_after else "No"
                }
                i+=1
                tokens.append(tok)
            tokenized_sentences.append(tokens)
            raw_sentences.append(sentence.text)
        return (tokenized_sentences, raw_sentences)

def spacy_segmenter(text):
    """
    Segmente le texte en phrases, et les phrases en tokens.
    La variable spacy_pipeline doit être définie globalement.

    arg1 (str) : le texte à segmenter 
    Retour (list[list[dict]]):  La liste des phrases contenant des listes de tokens.
                                Chaque token est un dict avec les clés "ID", "FORM", "Offset" et "SpaceAfter".
    """

    EOS_PUNCT=[".","?","!"]
    global spacy_pipeline
    doc = spacy_pipeline(text)
    
    # initialisation de tokenized_sentences et raw_sentences qui contiendront le résultat
    tokenized_sentences=[]
    raw_sentences=[]
    # ici pas de découpage en phrase : on parcours les tokens, et l'on détecte contextuellement le signal de EOS
    tokens=[]
    current_sent=""
    for i,tok in enumerate(doc): 
        eos=False        
        if re.match(r"\s+$",tok.text):
            if tok.text=="\n":
                eos=True
        else:
            tokens.append({
                "ID" : i+1,
                "FORM" : tok.text,
                "Offset" : (tok.idx, tok.idx + len(tok.text)),
                "SpaceAfter" :  "Yes" if tok.whitespace_ else "No"
            })
        current_sent+=tok.text+tok.whitespace_
        # détection du signar EOS (End of String)
        if eos or (tok.text in EOS_PUNCT and i+1<len(doc) and doc[i+1].text[0].isupper()):
            tokenized_sentences.append(tokens)
            raw_sentences.append(current_sent)
            # on réinitialise la phrase courante
            tokens=[]
            current_sent=""
    # pour la dernière phrase, on a pas eu le signal EOS
    if current_sent:
        tokenized_sentences.append(tokens)
        raw_sentences.append(current_sent)
    return (tokenized_sentences, raw_sentences)

t=ConllText("Le chaperon rouge va aux    champignons.\nil se souvient du chemin. C'est fini !",segmenter=spacy_segmenter)
print(t.to_conll())