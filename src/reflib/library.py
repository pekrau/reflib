"""Library to read, access and write references from BibTeX, RIS and CSL JSON file(s)
and optionally apply patches to the references.
"""

import copy
import json
import pathlib

import jsonpatch

from . import utils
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

    def read_directory(self, dirpath, patches=True):
        """Read the references files in the given directory.
        The format of each file is determined by its extension:
        - `.bib`, `.bibtex`: BibTeX
        - `.ris`: RIS
        - `.csl`, `.csljson`, `.json`: CSL JSON
        For each file, also reads and applies the corresponding patches
        file having the extension `.patches`, if it exists.
        """
        dirpath = pathlib.Path(dirpath)
        if not dirpath.exists() or not dirpath.is_dir():
            raise IOError(f"no such directory '{dirpath}'")
        for ext in ["bib", "bibtex", "ris", "csl", "csljson", "json"]:
            for filepath in dirpath.glob(f"*.{ext}"):
                self.read_file(filepath, patches=patches)

    def read_file(self, filepath, format=None, patches=False):
        """Read the references file, adding to the current references.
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
        self.read_text(
            filepath.read_text(),
            format=format,
            source=filepath,
            patches=patches,
        )

    def read_text(self, text, format, source=None, patches=None):
        """Read the bibliography text, adding to the current references.
        The currently allowed formats are (character case is not significant):
        - `bib`, `bibtex`: BibTeX
        - `ris`: RIS
        - `csl`, `.csljson`, `json`: CSL JSON
        """
        assert source is None or isinstance(source, pathlib.Path)
        match format.lower():
            case "bib" | "bibtex":
                parser = BibtexParser()
            case "ris":
                parser = RisParser()
            case "csl" | "csljson" | "json":
                parser = CslParser()
            case _:
                raise ValueError(f"unknown format '{format}'")
        parser.parse(text)
        for reference in parser:
            self.add(reference)
            self._sources[reference["id"]] = source
        # Important: apply patches *after* add.
        if patches:
            parser.patch(patches)

    def get_source(self, id_or_reference):
        "Return the source file for the given reference or its id. None if none."
        if isinstance(id_or_reference, dict):
            id_or_reference = id_or_reference["id"]
        return self._sources.get(id_or_reference)

    def get_sources(self):
        "Get the mapping of source files to set of reference identifiers."
        result = {}
        for id, filepath in self._sources.items():
            result.setdefault(filepath, set()).add(id)
        return result

    def save(self, manualpath):
        """Save the changes into patches files. The previous patches
        files are all updated, or deleted if nothing to store.

        Entries that have been added manually are stored in the
        `manualpath` file. No patch file is created for the
        `manualpath` file.
        """
        assert isinstance(manualpath, pathlib.Path)
        manual = []
        # Find the manually added references; either new (source None) or from 'manual.json'.
        for reference in self:
            source = self.get_source(reference)
            if source is None or source == manualpath:
                manual.append(reference)
        # Write out manually added references, if any.
        if manual:
            manualpath.write_text(utils.json_indent(manual))
        # Remove manually added references file, if no such references, but file exists.
        elif manualpath.exists():
            manualpath.unlink()
        # Write out patches for all but manually added entries.
        for filepath, refids in self.get_sources().items():
            if filepath is None or filepath == manualpath:
                continue
            patches = {}
            for refid in refids:
                patch = jsonpatch.make_patch(
                    self._original_references[refid], self[refid]
                )
                if patch:
                    patches[refid] = patch.patch
            patchfilepath = filepath.with_suffix(".patches")
            if patches:
                patchfilepath.write_text(utils.json_indent(patches))
            else:
                if patchfilepath.exists():
                    patchfilepath.unlink()
