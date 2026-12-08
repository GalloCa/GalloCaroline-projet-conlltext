import re 
import unicodedata
import spacy 
from spacy.tokens import Doc
import stanza

class Annotator:
    def load_complete_model():
        raise NotImplementedError

    def annotator(self, sentences):
        raise NotImplementedError

    def segmenter(self, text, no_seg=False):
        raise NotImplementedError

    @staticmethod
    def normaliser(text):
        # harmonisation unicode
        text = unicodedata.normalize("NFC", text)
        # normalisation des espaces par espaces standard
        text = re.sub(r"[\u00a0\u202f\t]", " ", text)
        # harmonisation apostrophes
        text = text.replace("’", "'").replace("‘", "'").replace("`", "'")
        # normalisaiton tiret
        text = re.sub(r"[---]", "-", text)
        # harmonisation guillement
        text = text.replace("«", '"').replace("»", '"').replace("“", '"').replace("”", '"')
        return text

    @staticmethod
    def strip_markup(self, text):
        """
        Remplace balise xml/html par nb espace équivalent pour conserver les offsets
        regex : balise ouvrant suivi de n'importe quel caratère sauf balise fermant suivi d'une balise fermante
        
        """
        return re.sub(r"<[^>]+>", lambda m: " " * len(m.group(0)), text)

    def preprocess(self, text):
        """application prétraitement texte avant pipeline spacy ou stanza"""
        return self.normaliser(self.strip_markup(self, text))

    def post_process_lemma(self, sentences, lemma_dict):
        pass

class StanzaAnnotator(Annotator):
    """Sous-classe d'Annotator utilisant Stanza."""
    def __init__(self, language):
        self.language = language
        self.segmenter_model= stanza.Pipeline(
                    lang=language,
                    processors="tokenize",
                    tokenize_no_ssplit=False,
                    verbose=False               # pour enlever message de progression
                )
        self.segmenter_no_ssplit = stanza.Pipeline(
                                lang=language,
                                processors="tokenize",
                                tokenize_no_ssplit=True,
                                verbose=False  
                                )
        
    def load_complete_model(self):
        """Chargement du modèle"""
        self.complete_model = stanza.Pipeline(
            lang=self.language, 
            processors="tokenize, pos, lemma, depparse",
            tokenize_pretokenized =True,
            verbose= False
        )

    def segmenter(self, text, no_seg=False): # si no_seg = True ne segmente pas en plusieurs phrases, tokenise uniquement le segment
        """Transforme texte brut en liste de phrase (list[str])"""
        clean_text = self.preprocess(text) # nettoyage du texte avec la méthode de la classe mère 
        model = self.segmenter_no_ssplit if no_seg else self.segmenter_model
        doc = model(clean_text)

        sentences_toks = []
        raw_sentences = []
        for sentence in doc.sentences:
            tokens = []
            all_toks = sentence.tokens
            for i, token in enumerate(all_toks, start=1):
                start, end = token.start_char, token.end_char
                if i < len(all_toks):
                    space = clean_text[end:all_toks[i].start_char]
                else:
                    space = clean_text[end:]

                tokens.append({
                            "ID" : i, 
                            "FORM" : token.text,
                            "Offset" : (start, end),
                            "SpaceAfter" : "Yes" if space else "No"
                })
            sentences_toks.append(tokens)
            raw_sentences.append(sentence.text)
        return sentences_toks, raw_sentences

    def annotator(self, sentences):
        input_sentences = [[tok["FORM"] for tok in sent] for sent in sentences]
        if not hasattr(self, "complete_model"):
            self.load_complete_model()

        output = self.complete_model(input_sentences)

        for sentence, output_sent in zip(sentences, output.sentences):
            for token, out_word in zip(sentence, output_sent.words):
                token["LEMMA"] = out_word.lemma
                token["UPOS"] = out_word.upos
                token["FEATS"] = out_word.feats if out_word.feats else "_"
                token["HEAD"] = out_word.head
                token["DEPREL"] = out_word.deprel
                           
    
class SpacyAnnotator(Annotator):

    language2model={
        "fr":"fr_core_news_sm",
        "en":"en_core_news_sm",
    }

    def __init__(self,language):
        self.language=language
        nlp = spacy.blank(language)
        nlp.add_pipe("sentencizer")
        self.segmenter_model = nlp
        self.tokenizer_only = spacy.blank(language)


    def _load_complete_model(self):
        if self.language in SpacyAnnotator.language2model:
            self.complete_model= spacy.load(
                    SpacyAnnotator.language2model[self.language], 
                    exclude=["tok2vec", "attribute_ruler", "ner"]
                )
        else:
            raise ValueError(f"Aucun modèle spaCy pour : {self.language}")

    def segmenter(self, text, no_seg=False):
        clean_text = self.preprocess(text)
        if no_seg:
            doc = self.tokenizer_only(clean_text)
            sents = [doc]
        else:
            doc = self.segmenter_model(clean_text)
            sents = doc.sents

        sentences_toks = []
        raw_sentences = []
        for sentence in sents:
            tokens = []     
            for i, token in enumerate(sentence, start=1):
                tokens.append({
                            "ID" : i,
                            "FORM" : token.text,
                            "Offset" : (token.idx, token.idx + len(token.text)),
                            "SpaceAfter" : "Yes" if token.whitespace_ else "No"
                        })
            sentences_toks.append(tokens)
            raw_sentences.append(sentence.text)
        return sentences_toks, raw_sentences
        
    def annotator(self, sentences):
        tokens, input_sentences = [], []
        for sentence in sentences:
            for index, token in enumerate(sentence):
                tokens.append(token["FORM"])
                input_sentences.append(index == 0)

        if not hasattr(self, "complete_model"):
            self.load_complete_model()
    
        doc = Doc(self.complete_model.vocab, words=tokens, sent_starts=input_sentences)
        doc = self.complete_model(doc)
    
        for sentence, output_sent in zip(sentences, doc.sents):
            for token, out_token in zip(sentence, output_sent.words):
                token["LEMMA"] = out_token.lemma_
                token["UPOS"] = out_token.pos_
                token["FEATS"] = str(out_token.morph) if str(out_token.morph) else "_"
                token["HEAD"] = (out_token.i - output_sent.start + 1) if out_token.head != out_token else 0
                token["DEPREL"] = out_token.dep_
                               