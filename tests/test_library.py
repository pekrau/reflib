"Test Library class."

from reflib.library import Library
from reflib.bibtex_parser import BibtexParser
from reflib.ris_parser import RisParser

from fixtures import *


def test_library_bibtex(BIBTEX):
    library = Library()
    library.read_text(BIBTEX, format="bibtex")
    assert len(library) == 7

    parser = BibtexParser()
    parser.parse(BIBTEX)
    assert list(library) == list(parser)


def test_library_ris(RIS):
    library = Library()
    library.read_text(RIS, format="ris")
    assert len(library) == 5

    parser = RisParser()
    parser.parse(RIS)
    assert list(library) == list(parser)


def test_id_casefold(BIBTEX):
    library = Library()
    library.read_text(BIBTEX, format="bibtex")
    assert all([id == id.casefold() for id, r in library.items()])
    assert "Mathew2026-jx" in library
