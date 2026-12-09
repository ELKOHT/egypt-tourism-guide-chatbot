import difflib
import json
import os
import random
import tempfile
from pathlib import Path

import nltk
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer
from nltk.tokenize import word_tokenize
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


BASE_DIR = os.path.dirname(os.path.abspath(__file__))

REQUIRED_NLTK_RESOURCES = [
    ("tokenizers/punkt", "punkt"),
    ("tokenizers/punkt_tab", "punkt_tab"),
    ("corpora/stopwords", "stopwords"),
    ("corpora/wordnet", "wordnet"),
]

# Conversational filler words not in NLTK's stopword list that dilute long queries
# or resemble domain keywords under fuzzy matching (e.g. "whether" vs "weather").
EXTRA_FILLER_WORDS = {
    "whether",
    "could",
    "would",
    "please",
    "really",
    "actually",
    "maybe",
    "want",
    "wondering",
    "give",
    "practical",
    "advice",
    "friend",
    "hey",  # handled by exact pattern matching when query is short
}


def ensure_nltk_data() -> None:
    """Ensure required NLTK datasets exist via NLTK_DATA or bundled ./nltk_data."""
    bundled_dir = Path(BASE_DIR) / "nltk_data"
    env_nltk_data = os.environ.get("NLTK_DATA", "").strip()
    candidates: list[Path] = []
    if env_nltk_data:
        for entry in env_nltk_data.split(os.pathsep):
            if entry.strip():
                candidates.append(Path(entry.strip()))
    candidates.append(bundled_dir)

    for candidate in reversed(candidates):
        candidate_str = str(candidate)
        if candidate_str in nltk.data.path:
            nltk.data.path.remove(candidate_str)
        nltk.data.path.insert(0, candidate_str)

    missing: list[tuple[str, str]] = []
    for resource_path, package_name in REQUIRED_NLTK_RESOURCES:
        try:
            nltk.data.find(resource_path)
        except LookupError:
            missing.append((resource_path, package_name))

    if not missing:
        return

    fallback_dir = Path(tempfile.gettempdir()) / "nltk_data"
    if str(fallback_dir) not in nltk.data.path:
        nltk.data.path.append(str(fallback_dir))

    download_dir: Path | None = None
    for candidate in (*candidates, fallback_dir):
        try:
            candidate.mkdir(parents=True, exist_ok=True)
            if os.access(candidate, os.W_OK):
                download_dir = candidate
                break
        except OSError:
            continue

    for _, package_name in missing:
        if download_dir is not None:
            nltk.download(package_name, download_dir=str(download_dir), quiet=True)
        else:
            nltk.download(package_name, quiet=True)


class TourismChatbotNLP:
    """TF-IDF + cosine similarity intent matcher for the Egypt Tourism Guide."""

    def __init__(
        self,
        intents_path: str | Path | None = None,
        confidence_threshold: float = 0.33,
        typo_cutoff: float = 0.79,
    ) -> None:
        ensure_nltk_data()

        if intents_path is None:
            intents_path = os.path.join(BASE_DIR, "data", "intents.json")
        self.intents_path = Path(intents_path)
        self.confidence_threshold = confidence_threshold
        self.typo_cutoff = typo_cutoff

        self.stop_words = set(stopwords.words("english")) | (
            EXTRA_FILLER_WORDS - {"hey"}
        )
        self.lemmatizer = WordNetLemmatizer()

        self.intents: list[dict] = []
        self.responses_by_tag: dict[str, list[str]] = {}
        self.pattern_texts: list[str] = []
        self.pattern_tags: list[str] = []
        self.intent_tags: list[str] = []
        self.intent_docs: list[str] = []

        self.vectorizer = TfidfVectorizer()
        self.tfidf_matrix = None
        self.intent_matrix = None
        self.vocab_list: list[str] = []

        self._load_and_fit()

    def _lemmatize_token(self, token: str) -> str:
        """Lemmatize nouns and clear -ing/-ed verb forms while preserving morning/evening."""
        lemma = self.lemmatizer.lemmatize(token)
        if lemma == token and token not in {"morning", "evening"} and token.endswith(("ing", "ed")):
            lemma = self.lemmatizer.lemmatize(token, pos="v")
        return lemma

    def preprocess(self, text: str) -> str:
        """Lowercase, tokenize, remove stopwords/punctuation, and lemmatize."""
        tokens = word_tokenize(text.lower())
        cleaned = [
            self._lemmatize_token(tok)
            for tok in tokens
            if tok.isalnum() and tok not in self.stop_words
        ]
        # Fallback to raw alphanumeric tokens if every token was a stopword (e.g. "who are you")
        if not cleaned:
            cleaned = [
                self._lemmatize_token(tok)
                for tok in tokens
                if tok.isalnum()
            ]
        return " ".join(cleaned)

    def _correct_typos(self, tokens: list[str]) -> list[str]:
        """Map slightly misspelled query tokens to the closest known vocabulary term."""
        vocab = self.vectorizer.vocabulary_
        corrected = []
        for tok in tokens:
            if tok in vocab or len(tok) < 5:
                corrected.append(tok)
            else:
                matches = difflib.get_close_matches(
                    tok, self.vocab_list, n=1, cutoff=self.typo_cutoff
                )
                if matches and abs(len(matches[0]) - len(tok)) <= 1:
                    corrected.append(matches[0])
                else:
                    corrected.append(tok)
        return corrected

    def _load_and_fit(self) -> None:
        with open(self.intents_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        self.intents = data.get("intents", [])
        self.responses_by_tag = {
            intent["tag"]: intent.get("responses", [])
            for intent in self.intents
        }

        self.pattern_texts = []
        self.pattern_tags = []
        self.intent_tags = []
        self.intent_docs = []

        for intent in self.intents:
            tag = intent["tag"]
            # Fallback intent has no patterns and only triggers below confidence threshold.
            if tag == "fallback":
                continue
            intent_patterns = []
            for pattern in intent.get("patterns", []):
                processed = self.preprocess(pattern)
                if processed:
                    self.pattern_texts.append(processed)
                    self.pattern_tags.append(tag)
                    intent_patterns.append(processed)
            if intent_patterns:
                self.intent_tags.append(tag)
                self.intent_docs.append(" ".join(intent_patterns))

        self.tfidf_matrix = self.vectorizer.fit_transform(self.pattern_texts)
        self.intent_matrix = self.vectorizer.transform(self.intent_docs)
        self.vocab_list = list(self.vectorizer.vocabulary_.keys())

    def predict(self, user_message: str) -> dict:
        """Predict intent, confidence score, and response for a user message."""
        processed_query = self.preprocess(user_message)
        if not processed_query:
            return self._fallback_response(0.0)

        query_tokens = self._correct_typos(processed_query.split())
        corrected_query = " ".join(query_tokens)

        query_vec = self.vectorizer.transform([corrected_query])
        pattern_sims = cosine_similarity(query_vec, self.tfidf_matrix).flatten()
        intent_sims = cosine_similarity(query_vec, self.intent_matrix).flatten()

        # Track max pattern similarity per intent tag
        max_pattern_by_tag: dict[str, float] = {}
        for score, tag in zip(pattern_sims, self.pattern_tags):
            s = float(score)
            if s > max_pattern_by_tag.get(tag, 0.0):
                max_pattern_by_tag[tag] = s

        # Blend pattern-level and intent-document cosine similarities per intent
        best_tag = "fallback"
        best_score = 0.0
        for idx, tag in enumerate(self.intent_tags):
            p_score = max_pattern_by_tag.get(tag, 0.0)
            i_score = float(intent_sims[idx])
            blended = 0.55 * p_score + 0.45 * i_score
            if blended > best_score:
                best_score = blended
                best_tag = tag

        known_count = sum(1 for tok in query_tokens if tok in self.vectorizer.vocabulary_)
        if known_count == 0:
            return self._fallback_response(0.0)

        coverage = known_count / len(query_tokens)
        # Penalize strongly when only a single known word matched alongside OOV words
        # (e.g. "what is the weather on Mars"), while preserving multi-keyword queries.
        if known_count == 1 and len(query_tokens) >= 2:
            adjusted_score = best_score * (coverage ** 2)
        else:
            adjusted_score = best_score * (0.85 + 0.15 * coverage)

        if adjusted_score < self.confidence_threshold:
            return self._fallback_response(adjusted_score)

        responses = self.responses_by_tag.get(best_tag, [])
        return {
            "intent": best_tag,
            "confidence": round(adjusted_score, 4),
            "reply": random.choice(responses) if responses else "",
        }

    def _fallback_response(self, score: float) -> dict:
        fallback_responses = self.responses_by_tag.get(
            "fallback",
            ["Sorry, I didn't understand that. Please ask a question about Egypt tourism."],
        )
        return {
            "intent": "fallback",
            "confidence": round(score, 4),
            "reply": random.choice(fallback_responses),
        }
