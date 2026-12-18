"""Library to read, access and write references from file(s) and
optionally apply patches to the references.
"""

import json
import pathlib

import jsonpatch

from .container import Container
from .bibtex_parser import BibtexParser
from .ris_parser import RisParser
from .csl_parser import CslParser


class Library(Container):
    """Library to read, access and write references from file(s)
    and optionally apply patches to the references.
    """

    def __init__(self, styling: BaseStyling | None = None):
        super().__init__(styling=styling)
        self._sources = {}  # Map from reference id to filepath.

    def read(self, filepath, format=None, patches=False, validate=True):
        """Read the references file, adding to the current references.
        Return the set of id's for the read references.
        - The `format` is determined from the filepath extension, unless
          it is explicitly given. The current formats are: 'bibtex', 'ris', 'csl'.
        - If `patches` is True, then load a patches file corresponding to the name
          of the references file (extension `.patches`). If a string, read that file.
          The file must be a JSON file containing an object having the `id`
          of each reference as key, and the JSON Patch to apply to it as value.
          The patches are applied before the references are added to those
          currently read, allowing the `id` of a reference to be changed.
        """
        filepath = pathlib.Path(filepath)
        if format is None:
            format = filepath.suffix.lstrip(".")
        if patches is True:
            patchesfilepath = filepath.with_suffix(".patches")
            if patchesfilepath.exists():
                patches = json.loads(patchesfilepath.read_text())
            else:
                patches = None
        elif patches:
            patches = json.loads(pathlib.Path(patches.read_text()))
        else:
            patches = None
        return self.read_text(
            filepath.read_text(),
            format=format,
            source=filepath,
            patches=patches,
            validate=validate,
        )

    def read_text(self, text, format, source=None, patches=None, validate=True):
        """Read the bibliography text, adding to the current references.
        The currently allowed formats are: 'bibtex', 'ris', 'csl'.
        Return the set of id's for the read references.
        """
        match format:
            case "bibtex" | "bib" | "BibTex":
                parser = BibtexParser()
            case "ris" | "RIS":
                parser = RisParser()
            case "csl" | "CSL JSON" | "csljson" | "csl-json":
                parser = CslParser()
            case _:
                raise ValueError(f"unknown format '{format}'")
        parser.parse(text, validate=validate)
        if patches:
            parser.modify(patches, validate=validate)
        result = set()
        for reference in parser:
            # Validation already done above, if specified.
            self.add(reference, validate=False)
            self._sources[reference["id"]] = source
            result.add(reference["id"])
        return result

    def get_source(self, id_or_reference):
        "Return the source file for the given reference or its id."
        if isinstance(id_or_reference, dict):
            id_or_reference = id_or_reference["id"]
        return self._sources[id_or_reference]


if __name__ == "__main__":
    from .styling import DefaultStyling

    library = Library(DefaultStuling())
    library.read("~/Att_konfrontera_lejonen/referenser")
