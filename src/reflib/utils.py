"Various utility functions."

import string
import unicodedata

SAFE_CHARACTERS = set(string.ascii_letters + string.digits + "-_")  # Blank is not safe.


def safe(s, casefold=True):
    "Make string safe: convert to ASCII and replace non-safe characters with '-'."
    result = unicodedata.normalize("NFKD", s).encode("ASCII", "ignore").decode("utf-8")
    if casefold:
        result = result.casefold()
    return "".join([c if c in SAFE_CHARACTERS else "-" for c in result])
