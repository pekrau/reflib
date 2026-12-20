"Parse references from RIS format text, converting to CSL JSON."

from . import utils
from .container import Container


class RisParser(Container):
    """Parse references from RIS format text, converting to CSL JSON.
    The references are added to the current.
    """

    def parse(self, text):
        entry = {}
        key = None
        for line in text.split("\n"):
            if not line:
                continue
            key = line[:2].strip() or key
            if key == "ER":
                self.add(self.convert_entry(entry))
                entry = {}
            else:
                entry.setdefault(key, []).append(line[6:].strip())

    def convert_entry(self, entry):
        self.reference = reference = {"id": None}  # Placeholder for id.
        self.entry = entry
        match entry["TY"][0]:
            case "JOUR" | "EJOUR" | "INPR":
                reference["type"] = "article-journal"
            case "BOOK" | "EBOOK" | "EDBOOK" | "CONF":
                reference["type"] = "book"
            case "CHAP" | "ECHAP":
                reference["type"] = "chapter"
            case "MGZN":
                reference["type"] = "article-magazine"
            case "NEWS":
                reference["type"] = "article-newspaper"
            case "CPAPER":
                reference["type"] = "paper-conference"
            case "RPRT":
                reference["type"] = "report"
            case "THES":
                reference["type"] = "thesis"
            case "UNPB":
                reference["type"] = "manuscript"
            case "ELEC":
                reference["type"] = "webpage"
            case _:
                raise ValueError(f"cannot handle RIS type '{entry['TY'][0]}'")
        self.set("id", "ID")
        self.set("title", "TI", "T1")
        if values := (entry.get("AU", []) + entry.get("A1", [])):
            reference["author"] = self.convert_names(values)
        if values := (entry.get("A2", []) + entry.get("ED", [])):
            reference["editor"] = self.convert_names(values)
        if values := (entry.get("A3", []) + entry.get("A4", [])):
            reference["translator"] = self.convert_names(values)
        self.set("container-title", "JO", "JF", "T2")
        self.set("container-title-short", "JA", "J1", "J2", "T2")
        self.set("collection-title", "T3")
        self.set("volume", "VL")
        self.set("issue", "IS")
        if values := (entry.get("SP", []) + entry.get("EP", []) + entry.get("SE", [])):
            if len(values) == 2:
                reference["page"] = "-".join(values)
            else:
                reference["page"] = values[0]
        self.set("edition", "ET")
        for key in ["DA", "Y1", "Y2", "PY"]:
            if value := "".join(entry.get(key, [])):
                reference["issued"] = self.convert_date(value)
                break
        self.set("abstract", "AB", "N2")
        self.set("language", "LA")
        self.set("publisher", "PB")
        self.set("publisher-place", "CY")
        self.set("keyword", "KW", delimiter="; ")
        self.set("DOI", "DO")
        if reference["type"] == "book":
            self.set("ISBN", "SN")
        else:
            self.set("ISSN", "SN")
        for url in entry.get("UR", []):
            if "doi" in url:  # Heuristic parsing.
                if "DOI" not in reference:
                    parts = url.split("/")
                    if len(parts) >= 2:
                        reference["DOI"] = "/".join(parts[-2:])
            elif "pubmed" in url:  # Heuristic parsing.
                if "PMID" not in reference:
                    parts = url.split("/")
                    reference["PMID"] = parts[-1]
            elif "URL" not in reference:  # Can keep only one URL?
                reference["URL"] = url
        self.set("note", "N1")
        if reference["id"]:
            reference["id"] = utils.safe(reference["id"])
        else:  # If no id in the source, then generate and set it.
            self.set_id(reference)
        return reference

    def set(self, key, *ekeys, delimiter=" "):  # Note: default is a blank.
        values = []
        for ekey in ekeys:
            values.extend(self.entry.get(ekey, []))
        if values:
            if delimiter:
                self.reference[key] = delimiter.join(values)
            else:
                self.reference[key] = values

    def convert_names(self, values):
        "Convert the values into a list of CSL JSON names."
        assert isinstance(values, list)
        result = []
        for value in values:
            parts = [p.strip() for p in value.split(",")]
            name = {"family": parts[0]}
            if len(parts) >= 2:
                name["given"] = parts[1]
            if len(parts) >= 3:
                name["suffix"] = parts[2]
            result.append(name)
        return result

    def convert_date(self, value):
        "Convert the value to a CSL JSON date."
        parts = "".join(value).split("/")
        date = [parts[0]]
        if len(parts) >= 2:
            date.append(parts[1])
            if len(parts) >= 3:
                date.append(parts[2])
        return {"date-parts": [date]}
