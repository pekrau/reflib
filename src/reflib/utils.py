"Various utilities."

import importlib.metadata
import json
import string
import time
import unicodedata

SAFE_CHARACTERS = set(string.ascii_letters + string.digits + "-_")  # Blank is not safe.


def get_version():
    "Get the version for this package."
    return importlib.metadata.version("reflib")


def safe(s, casefold=True):
    "Make string safe: convert to ASCII and replace non-safe characters with '-'."
    result = unicodedata.normalize("NFKD", s).encode("ASCII", "ignore").decode("utf-8")
    if casefold:
        result = result.casefold()
    return "".join([c if c in SAFE_CHARACTERS else "-" for c in result])


def json_indent(data, indent=None):
    "JSON to string, indent partially if not specified."
    if indent is None:
        if isinstance(data, dict):
            content = ",\n  ".join(
                [
                    f'"{key}": {json.dumps(value, ensure_ascii=False)}'
                    for key, value in data.items()
                ]
            )
            return f"{{\n  {content}\n}}"
        elif isinstance(data, list):
            content = ",\n  ".join(
                [json.dumps(value, ensure_ascii=False) for value in data]
            )
            return f"[\n  {content}\n]"
        else:
            return json.dumps(data, ensure_ascii=False)
    else:
        return json.dumps(data, ensure_ascii=False, indent=indent)


def log(*items):
    with open("log.txt", "a") as outfile:
        for item in items:
            if isinstance(item, (list, dict)):
                item = json.dumps(item, ensure_ascii=False, indent=2)
            outfile.write(str(item))
            outfile.write("\n")


class Timer:
    "CPU timer."

    def __init__(self):
        self.start = time.perf_counter()

    def __str__(self):
        return f"{round(1000 * (time.perf_counter() - self.start))} ms"


if __name__ == "__main__":
    data = json_indent(dict(a=dict(b=1, c="apaloeor"), b=[1, 2, 3]))
    json.loads(data)
    print(data)
    data = json_indent(["qpwo", 2, 3, dict(b=2, c=1234)])
    json.loads(data)
    print(data)
