"""Text preprocessing for job titles.

Author: Srishti Sharma

Shared by NB02 (keywords and clustering) and NB03 (recommender). Input is the
normalised title (title_norm) created in NB01, so lower-casing and punctuation
handling are not repeated here. The rule-based categories do not use this module.
"""

from functools import lru_cache

import pandas as pd
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer

# Advert filler that says nothing about the work itself
FILLER_WORDS = frozenset({
    "need", "needed", "needs", "looking", "look", "seeking", "search", "searching",
    "require", "required", "want", "wanted", "hire", "hiring", "someone", "somebody",
    "job", "please",
})

# Terms that WordNet would wrongly shorten (for example "ios" to "io")
PROTECTED_TERMS = frozenset({
    "ios", "css", "aws", "saas", "sass", "sms", "cms", "gps", "ops", "devops",
    "sales", "analytics", "canvas", "atlas", "pandas", "keras", "nodejs", "vuejs",
    "reactjs", "nextjs", "windows", "analysis", "media", "us", "uses", "js", "ms", "vs",
    "os", "lms", "pos", "gis", "ats", "sas", "es", "las", "des",
})

_LEMMATIZER = WordNetLemmatizer()


@lru_cache(maxsize=1)
def stop_words():
    """NLTK English stopwords (with and without apostrophes) plus advert filler."""
    base = set(stopwords.words("english"))
    base |= {word.replace("'", "") for word in base}
    base -= {"shell", "shed"}  # real words created by removing apostrophes
    return frozenset(base | FILLER_WORDS)


@lru_cache(maxsize=None)
def lemmatise(token):
    """Noun lemma of one token; protected terms and tokens with symbols are unchanged."""
    if token in PROTECTED_TERMS or not token.isalpha():
        return token
    return _LEMMATIZER.lemmatize(token)


def tokenise(title_norm):
    """Tokens of one normalised title without stopwords, single characters or numbers."""
    stops = stop_words()
    tokens = []
    for token in title_norm.split():
        if len(token) < 2 or token.isdigit() or token in stops:
            continue
        lemma = lemmatise(token)
        if lemma not in stops:
            tokens.append(lemma)
    return tokens


def preprocess_titles(title_norm):
    """Space-joined tokens for a Series of normalised titles (each unique title done once)."""
    values = title_norm.fillna("").astype(str)
    lookup = {title: " ".join(tokenise(title)) for title in values.unique()}
    return pd.Series(values.map(lookup), index=title_norm.index, dtype="string")
