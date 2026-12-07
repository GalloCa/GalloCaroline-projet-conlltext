import stanza
import spacy
from spacy.tokens import Doc

class  Annotator:

    def _load_complete_model(self):
        raise NotImplementedError
    def annotator(self):
        raise NotImplementedError
    def segmenter(self,text):
        raise NotImplementedError    

class StanzaAnnotator(Annotator):

    def __init__(self,language):
        self.language=language
        self.segmenter_model= stanza.Pipeline(
            lang=language,
            processors="tokenize",
            tokenize_no_ssplit=False
        )

    def _load_complete_model(self):
        """
            Lance le chargement du modèle complet (pas automatique, seulement si on lance annotator)
        """
        self.complete_model= stanza.Pipeline(
            lang=self.language,
            processors="tokenize,pos,lemma,depparse", # ici on ne met pas "mwt", car on veut éviter les multi-word tokens
            tokenize_pretokenized=True
        )

    def annotator(self,sentences):
        """
            On lance la pipeline d'annotation sur une liste de phrases déjà tokenisée.
            Le résultat de l'annotation consiste en l'ajout des propriétés "LEMMA", "UPOS", "FEATS", "HEAD" et "DEPREL"
        """

        # On construit une liste de liste de string, car c'est ce qu'attend le pipeline de Stanza
        # quand on a un texte présegmenté et prétokenisé
        input_sentences=[[ token["FORM"] for token in sentence] for sentence in sentences]
        if not hasattr(self,"complete_model"):
            self._load_complete_model()
        # on lance le pipeline pour pos,lemma,depparse
        output= self.complete_model(input_sentences)
        # on parcours en parallèle les phrases en entrées et les phrases en sortie
        for sentence, output_sentence in zip(sentences, output.sentences):
            # ici on assimile word et token
            for token, output_token in zip(sentence,output_sentence.words): 
                token['LEMMA']=output_token.lemma
                token['UPOS']=output_token.upos
                token['FEATS']=output_token.feats
                token['HEAD']=output_token.head
                token['DEPREL']=output_token.deprel
        
    def segmenter(self,text):
        """
        Segmente le texte en phrases, et les phrases en tokens.

        arg1 (str) : le texte à segmenter 
        Retour (list[list[dict]],list[str]): tuple contenant deux éléments
            1/ La liste des phrases contenant des listes de tokens. Chaque token est un dict avec les clés "ID", "FORM", "Offset" et "SpaceAfter".
            2/ la liste des phrases en texte brut
        """

        doc = self.segmenter_model(text)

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
                    "Offset": (token.start_char,token.end_char),
                    "SpaceAfter": "Yes" if token.spaces_after else "No"
                }
                i+=1
                tokens.append(tok)
            tokenized_sentences.append(tokens)
            raw_sentences.append(sentence.text)
        return (tokenized_sentences, raw_sentences)

class SpacyAnnotator(Annotator):

    language2model={
        "fr":"fr_core_news_sm",
        "en":"en_core_news_sm",
    }

    def __init__(self,language):
        self.language=language
        # ici on charge uniquement les modèles de tokenisation et segmentation
        nlp = spacy.blank(language)
        nlp.add_pipe("sentencizer")
        self.segmenter_model = nlp


    def _load_complete_model(self):
        """
            Lance le chargement du modèle complet (pas automatique, seulement si on lance annotator).
            Peut échouer si la langue n'est pas définie dans le dict language2model
        """
        if self.language in SpacyAnnotator.language2model:
            self.complete_model= spacy.load(
                SpacyAnnotator.language2model[self.language], 
                exclude=["tok2vec", "attribute_ruler", "ner"]
            )
        else:
            print("Warning : no model for language ",self.language)

    def segmenter(self,text):
        """
        Segmente le texte en phrases, et les phrases en tokens.

        arg1 (str) : le texte à segmenter 
        Retour (list[list[dict]],list[str]): tuple contenant deux éléments
            1/ La liste des phrases contenant des listes de tokens. Chaque token est un dict avec les clés "ID", "FORM", "Offset" et "SpaceAfter".
            2/ la liste des phrases en texte brut
        """

        doc = self.segmenter_model(text)

        # initialisation de tokenized_sentences et raw_sentences qui contiendront le résultat
        tokenized_sentences=[]
        raw_sentences=[]
        for sentence in doc.sents:
            tokens=[]
            i=1
            # attention stanza différencie word et tok (pour les amalgames)
            for token in sentence:
                tok={
                    "ID":i,
                    "FORM":token.text,
                    "Offset" :(token.idx,token.idx+len(token.text)),
                    "SpaceAfter": "Yes" if tok.whitespace_ else "No"}
                i+=1
                tokens.append(tok)
            tokenized_sentences.append(tokens)
            raw_sentences.append(sentence.text)
        return (tokenized_sentences,raw_sentences)

    def annotator(self,sentences):
        """
            On lance la pipeline d'annotation sur une liste de phrases déjà tokenisée.
            Le résultat de l'annotation consiste en l'ajout des propriétés "LEMMA", "UPOS", "FEATS", "HEAD" et "DEPREL"
        """

        # On construit deux listes : la liste des tokens (à plat), et la liste des index de début de phrase
        # car c'est ce qu'attend le pipeline de Stanza
        # quand on a un texte présegmenté et prétokenisé
        tokens=[]
        beginning_of_sents=[]
        for sentence in sentences:
            for index, token in enumerate(sentence):
                tokens.append(token)
                # True uniquement pour le premier mot de chaque phrase
                beginning_of_sents.append(index == 0)

        if not hasattr(self,"complete_model"):
            self._load_complete_model()

        if hasattr(self,"complete_model"): 
            # on construit l'objet doc sans relancer la tokenisation
            doc = Doc(self.complete_model.vocab, words=tokens, sent_starts=beginning_of_sents)
            
            # on applique maintenant la suite du pipeline
            doc= self.complete_model(doc)
            # on parcours en parallèle les phrases en entrées et les phrases en sortie
            for sentence, output_sentence in zip(sentences,doc.sents):
                for token,output_token in zip(sentence,output_sentence):
                    token['LEMMA']=output_token.lemma_
                    token['UPOS']=output_token.pos_
                    token['FEATS']=output_token.morph
                    token['HEAD']=output_token.head.i - output_sentence.start + 1
                    token['DEPREL']=output_token.dep_

    


annotator=StanzaAnnotator("fr")
t=ConllText("Le chaperon rouge va aux    champignons.\nil se souvient du chemin. C'est fini !",annotator)
t.run_annotator()
print(t.to_conll())