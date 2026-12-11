import re

STOPWORDS = frozenset(
    "a an and are as at be been by can could do does for from has have how i in into is it its "
    "may of on or our should so such than that the their them then there these they this those "
    "to use used using via was we were what when where which while who why will with would you your".split()
)


def tokenize(text: str) -> list[str]:
    """Lower-case word tokens without stop words (no stemming, so exact technical terms survive)."""
    return [t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOPWORDS]


def keywords(text: str) -> list[str]:
    """Distinct tokens in order of first appearance."""
    seen, out = set(), []
    for token in tokenize(text):
        if len(token) > 1 and token not in seen:
            seen.add(token)
            out.append(token)
    return out
