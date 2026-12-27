"""Retrieval chatbot: match a question to the closest trained pattern."""
import json
import re

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.pipeline import make_union

FALLBACK = "Sorry, I did not understand that. Try one of these topics, or ask to contact support."
SUGGESTIONS = ["Delivery time", "Return policy", "Payment methods", "Contact support"]


def normalise(text):
    return " ".join(re.sub(r"[^\w\s]", " ", text.lower().replace("'s", " is")).split())


class Chatbot:
    def __init__(self, path="intents.json", threshold=0.35):
        with open(path, encoding="utf-8") as handle:
            intents = json.load(handle)
        self.threshold = threshold
        self.answers, self.labels, patterns = {}, [], []
        for intent in intents:
            if not intent.get("name") or not intent.get("patterns") or not intent.get("answer"):
                raise ValueError("Each intent needs a name, patterns and an answer.")
            self.answers[intent["name"]] = intent["answer"]
            for pattern in intent["patterns"]:
                patterns.append(normalise(pattern))
                self.labels.append(intent["name"])
        # Words give meaning; character pieces tolerate spelling mistakes.
        self.vectorizer = make_union(TfidfVectorizer(ngram_range=(1, 2)),
                                     TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5)))
        self.matrix = self.vectorizer.fit_transform(patterns)

    def reply(self, message):
        scores = cosine_similarity(self.vectorizer.transform([normalise(message)]), self.matrix)[0]
        best = int(scores.argmax())
        if scores[best] < self.threshold:
            return {"intent": None, "answer": FALLBACK, "suggestions": SUGGESTIONS}
        name = self.labels[best]
        extra = SUGGESTIONS if name == "greeting" else []
        return {"intent": name, "answer": self.answers[name], "suggestions": extra}
