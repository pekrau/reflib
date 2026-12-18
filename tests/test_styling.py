"Test styling."

from reflib.bibtex_parser import BibtexParser
from reflib.styling import DefaultStyling

from fixtures import *


def test_styling(BIBTEX):
    "Test the output from DefaultStyling."
    parser = BibtexParser()
    parser.parse(BIBTEX)
    references = list(parser)
    assert len(references) == 7

    styling = DefaultStyling()
    citation = build_string(styling.get_citation(references[0]))
    assert citation == "Lie-Panis et al. 2026"
    record = build_string(styling.get_record(references[0]))
    assert (
        record
        == "Lie-Panis J, Fitouchi L, Baumard N, and André JB. 2026. Why human societies adopt rigid moral rules: The efficiency-robustness trade-off. _Proc. Natl. Acad. Sci. U. S. A._ 123(28):e2535467123."
    )

    citation = build_string(styling.get_citation(references[1]))
    assert citation == "Williams et al. 2026"
    record = build_string(styling.get_record(references[1]))
    assert (
        record
        == "Williams D, Wilkinson S, and Miyazono K. 2026. _The Social Roots of Delusions_. Oxford, England: Oxford University Press."
    )


def test_used_sort(BIBTEX):
    "Test sorting of used references."
    parser = BibtexParser(styling=DefaultStyling())
    parser.parse(BIBTEX)
    references = list(parser)
    assert len(references) == 7

    parser.set_used("Mathew2026-jx")
    parser.set_used("De_Waal2016-wh")
    parser.set_used("Popper2017-ox")
    parser.set_used("Lie-Panis2026-qc")
    used = parser.used_references()
    assert len(used) == 4
    assert used[1]["id"] == "Lie-Panis2026-qc".casefold()


def build_string(generator):
    result = []
    for token in generator:
        match token:
            case "__italic__":
                result.append("_")
            case "__bold__":
                result.append("**")
            case _:
                result.append(token)
    return "".join(result)
