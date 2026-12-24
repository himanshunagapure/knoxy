import re


def normalize(text: str) -> str:
    """Lowercase words padded with spaces, so 'Java' won't match 'JavaScript'."""
    words = re.findall(r"[\w+#]+", text.casefold())
    return f" {' '.join(words)} "
