"""
Module Annotator : définit la classe mère Annotator.
    - Prétraitements communs : normalisation Unicode / typographique, masquage des balises XML
    en préservant les offsets et régularisation des lemmes.
    - Sous-classes spécialisées : SpacyAnnotator et StanzaAnnotator, qui encapsulent leurs pipelines
    respectifs pour la segmentation, la tokenisation et l'annotation morphosyntaxique/syntaxique.
    Ce module est importé par run.py et ConllText.py ; il ne se lance pas tout seul.
"""

import re 
import unicodedata
import shelve
import dbm
import spacy 
from spacy.tokens import Doc
import stanza

class Annotator:
    """
    Un objet abstrait qui définit l'interface commune d'annotation et mutualise 
    les prétraitements textuels ainsi que la régularisation des lemmes.

    Propriétés publiques : aucune sur la classe mère ; définies dans les sous-classes :
        - language, segmenter_model, complete_model, lexique_shelve_path

    Méthodes publiques :
        load_complete_model : ne reçoit rien ; méthode abstraite à implémenter 
                              dans les sous-classes pour charger le pipeline complet
        segmenter : reçoit un texte brut (str) et un booléen no_seg (False par défaut) ;
                    méthode abstraite renvoyant le couple (sentences, raw_sentences)
        annotator : reçoit la liste des phrases tokenisées (list[list[dict]]) ;
                    méthode abstraite enrichissant les tokens en place
                    (LEMMA, UPOS, FEATS, HEAD, DEPREL)
        normaliser : (@staticmethod) reçoit un texte (str) ; harmonise l'Unicode (NFC),
                     les espaces, apostrophes, tirets et guillemets en conservant les offsets
        strip_markup : (@staticmethod) reçoit un texte (str) ; remplace les balises XML/HTML
                       par un nombre équivalent d'espaces pour préserver les offsets
        preprocess : reçoit un texte (str) ; enchaine strip_markup et normaliser
        post_process_lemma : reçoit la liste des phrases annotées (list[list[dict]]) ;
                              remplace les lemmes absents du dictionnaire shelve (LeXiK) par le candidat 
                              le plus fréquent de même UPOS ou par la forme fléchies, 
                              et sauvegarde l'ancien lemme dans 'old_lemma'
    
        Attributs privés : aucun sur la classe mère
        
    """
    def __init__(self, lexique_shelve_path):
        self.lexique_shelve_path = lexique_shelve_path

    def load_complete_model(self):
        """Charge le pipeline complet d'annotation dans la sous-classe"""
        raise NotImplementedError

    def annotator(self, sentences):
        """Enrichit les phrases tokénisées avec LEMMA, UPOS, FEATS, HEAD et DEPREL"""
        raise NotImplementedError

    def segmenter(self, text, no_seg=False):
        """Segmente et tokenise un texte brut en (sentences, raw_sentences)"""
        raise NotImplementedError

    @staticmethod
    def normaliser(text):
        """Harmonise Unicode, espaces, apostrophes, tirets et guillemets en conservant les offsets."""
        # Harmonisation unicode
        text = unicodedata.normalize("NFC", text)
        # Normalisation des espaces par espaces standard
        text = re.sub(r"[\u00a0\u202f\t]", " ", text)
        # Harmonisation apostrophes
        text = text.replace("’", "'").replace("‘", "'").replace("`", "'")
        # Normalisation tiret
        text = re.sub(r"[—–−]", "-", text)
        # Harmonisation guillement
        text = text.replace("«", '"').replace("»", '"').replace("“", '"').replace("”", '"')
        return text

    @staticmethod
    def strip_markup(text):
        """Remplace les balises XML/HTML par un nombre équivalent d'espaces pour préserver les offsets"""
        return re.sub(r"<[^>]+>", lambda m: " " * len(m.group(0)), text)

    def preprocess(self, text):
        """Applique le prétraitement texte avant les pipelines spaCy ou Stanza"""
        return self.normaliser(self.strip_markup(text))

    def post_process_lemma(self, sentences):
        """Parcourt la liste des phrases annotées et régularise en place les 
        lemmes probablement hallucinés à partir du dictionnaire shelve"""
        if not self.lexique_shelve_path:
            return
        
        try : 
            db = shelve.open(self.lexique_shelve_path, flag='r')
        except dbm.error :
            print(f"[Attention] Dictionnaire introuvable : {self.lexique_shelve_path}. "
              "Lemmes non régularisés.")
            return
        
        with db :
            all_lemmas = db.get("__ALL_LEMMAS__", set())
            for sentence in sentences :
                for token in sentence :
                    form = token["FORM"]
                    form_low = form.lower()
                    lemma = token.get("LEMMA", "_")
                    lemma_low = lemma.lower()
                    upos = token.get("UPOS", "_")

                    # Ignore la ponctuation, les nombres ou les symboles
                    if upos in ("PUNCT", "NUM", "SYM", "X"):
                        continue
                    # si le lemme apparait dans le dictionnaire on ne le touche pas        
                    if lemma_low in all_lemmas:
                        continue

                    # Sinon probablement halluciné
                    token["old_lemma"] = lemma
                    if form_low in db : 
                        candidats = db[form_low]
                        found_lemma = None
                        for lemme_candidat, pos_candidat in candidats :
                            if pos_candidat == upos : 
                                found_lemma = lemme_candidat
                                break
                        # Si trouvé avec la bonne UPOS, on l'utilise sinon le candidat le plus fréquent
                        token["LEMMA"] = found_lemma if found_lemma else candidats[0][0]
                    else : 
                        token["LEMMA"] = form_low # Forme inconnue, on met la forme à la place du lemme 

class StanzaAnnotator(Annotator):
    """Sous-classe d'Annotator utilisant Stanza."""
    def __init__(self, language, lexique_shelve_path=None):
        super().__init__(lexique_shelve_path)
        self.language = language
        self.segmenter_model= stanza.Pipeline(
                    lang=language,
                    processors="tokenize",
                    tokenize_no_ssplit=False,
                    verbose=False  # pour enlever message de progression
                )
        self.segmenter_no_ssplit = stanza.Pipeline(
                                lang=language,
                                processors="tokenize",
                                tokenize_no_ssplit=True,
                                verbose=False  
                                )
        
    def load_complete_model(self):
        """Chargement du modèle complète Stanza"""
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
        """Annote les phrases pré-tokénisées en place avec Stanza"""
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
    """Sous-classe Annotator utilisant spaCy"""
    language2model={
        "fr":"fr_core_news_sm",
        "en":"en_core_web_sm",
    }

    def __init__(self, language, lexique_shelve_path=None):
        super().__init__(lexique_shelve_path)
        self.language=language
        nlp = spacy.blank(language)
        nlp.add_pipe("sentencizer")
        self.segmenter_model = nlp
        self.tokenizer_only = spacy.blank(language)


    def load_complete_model(self):
        """Chargement du modèle complet spaCy."""
        if self.language in SpacyAnnotator.language2model:
            self.complete_model= spacy.load(
                    SpacyAnnotator.language2model[self.language], 
                    exclude=["tok2vec", "attribute_ruler", "ner"]
                )
        else:
            raise ValueError(f"Aucun modèle spaCy pour : {self.language}")

    def segmenter(self, text, no_seg=False):
        """Transforme texte brut en liste de phrase (list[str])"""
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
        """Annote les phrases pré-tokénisées en place avec spaCy"""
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
                               