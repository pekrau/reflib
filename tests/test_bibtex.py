"Test parsing of BibTex into CSL JSON."

from reflib.bibtex_parser import BibtexParser

from fixtures import *


def test_bibtex(BIBTEX):
    parser = BibtexParser()
    parser.parse(BIBTEX)
    references = list(parser)
    assert len(references) == 7

    # import json

    # with open("bibtex.json", "w") as outfile:
    #     json.dump(references, outfile, ensure_ascii=False, indent=2)
    # parser.write("csl_json.json")
