"Parse references from CSL JSON text."

import json

from .container import Container


class CslParser(Container):
    """Parse references from CSL JSON text.
    CSL JSON is the native format for this package, so not much do to...
    The references are added to the current.
    """

    def parse(self, text):
        for entry in json.loads(text):
            self.add(entry)
