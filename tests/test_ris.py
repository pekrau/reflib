"Test parsing of RIS into CSL JSON."

from reflib.ris_parser import RisParser

from fixtures import *


def test_ris(RIS):
    parser = RisParser()
    parser.parse(RIS)
    references = list(parser)
    assert len(references) == 5

    # import json

    # with open("ris.json", "w") as outfile:
    #     json.dump(references, outfile, ensure_ascii=False, indent=2)
