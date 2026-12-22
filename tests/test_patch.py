"Test patching of references."

from reflib.bibtex_parser import BibtexParser

from fixtures import *


def test_id_patch(BIBTEX):
    parser = BibtexParser()
    parser.parse(BIBTEX)
    assert "lie-panis2026-qc" in parser
    assert parser["lie-panis2026-qc"]["id"] == "lie-panis2026-qc"
    assert "lie-panis2026" not in parser
    patches = {
        "lie-panis2026-qc": [dict(op="replace", path="/id", value="lie-panis2026")]
    }
    parser.patch(patches)
    assert "lie-panis2026-qc" not in parser
    assert "lie-panis2026" in parser

    # import json

    # with open("bibtex_patched.json", "w") as outfile:
    #     json.dump(list(parser), outfile, ensure_ascii=False, indent=2)
    # assert parser["lie-panis2026"]["id"] == "lie-panis2026"
