"""Count occurrences with stable ordering across Python hash seeds."""


def counts(text, style):
    words = text.lower().split()
    for word in sorted(set(words)):
        label = word.upper() if style == "upper" else word
        yield f"{label} {words.count(word)}"
