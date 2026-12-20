"Parse references from BibTex format text, converting to CSL JSON."

import calendar
import string

import bibtexparser as bp
import bibtexparser.middlewares as bpm

from .container import Container

MONTHS = dict(
    [
        (name.lower(), number)
        for number, name in enumerate(calendar.month_name[1:], start=1)
    ]
)
MONTHS.update(
    dict(
        [
            (name.lower(), number)
            for number, name in enumerate(calendar.month_abbr[1:], start=1)
        ]
    )
)


class BibtexParser(Container):
    """Parse references from BibTex format text, converting to CSL JSON.
    The references are added to the current.
    """

    def parse(self, text):
        layers = [
            bpm.NormalizeFieldKeys(),  # Normalize field keys to lowercase.
            bpm.MonthIntMiddleware(),  # Replace month values with month numbers.
            bpm.SeparateCoAuthors(),  # Co-authors separated as list of strings.
            bpm.SplitNameParts(),  # Individual Names split into first, von, last, jr parts.
        ]
        for entry in bp.parse_string(text, append_middleware=layers).entries:
            self.add(self.convert_entry(entry))

    def convert_entry(self, entry):
        "Convert a BibTex entry into a CSL JSON reference."
        self.reference = reference = {"id": entry.key.casefold()}
        self.entry = entry
        match entry.entry_type:
            case "article":
                reference["type"] = "article-journal"
            case "book" | "proceedings":
                reference["type"] = "book"
            case "inbook":
                reference["type"] = "chapter"
            case "incollection":
                reference["type"] = "collection"
            case "inproceedings":
                reference["type"] = "paper-conference"
            case "techrepo":
                reference["type"] = "report"
            case "phdthesis":
                reference["type"] = "thesis"
            case "unpublished":
                reference["type"] = "manuscript"
            case "misc":
                reference["type"] = "webpage"
            case _:
                raise ValueError(f"cannot handle BibTex type '{entry.entry_type}'")
        self.set("title")
        self.set_names("author")
        self.set_names("editor")
        self.set("container-title", "journal", "booktitle")
        self.set("collection-title", "series")
        self.set("volume")
        self.set("issue", "number")
        if field := entry.get("pages"):
            reference["page"] = field.value.replace("--", "-")
        self.set("edition")
        if year := entry.get("year"):
            if month := entry.get("month"):
                month = month.value
            else:
                month = None
            reference["issued"] = self.convert_date(year.value, month)
        self.set("abstract")
        self.set("language")
        self.set("publisher", "publisher", "school")
        self.set("publisher-place", "address")
        self.set("keyword", "keywords")
        for key in ["doi", "isbn", "issn", "pmid", "pmcid", "url"]:
            self.set(key.upper(), key)
        # Handle website as represented in Paperpile.
        if entry.entry_type == "misc":
            if field := entry.get("howpublished"):
                try:
                    pos = field.value.index("http")
                except ValueError:
                    pass
                else:
                    reference["URL"] = field.value[pos:].rstrip("}")
                    reference["type"] = "webpage"
            if field := entry.get("note"):
                if field.value.startswith("Accessed:"):
                    parts = field.value.split()
                    if len(parts) == 2:
                        parts = parts[1].split("-")
                        if len(parts) == 3:
                            reference["accessed"] = self.convert_date(
                                parts[0], parts[1], parts[2]
                            )
        return reference

    def set(self, key, *ekeys):
        if not ekeys:
            ekeys = [key]
        for ekey in ekeys:
            if field := self.entry.get(ekey):
                self.reference[key] = field.value
                return

    def set_names(self, key):
        if field := self.entry.get(key):
            self.reference[key] = self.convert_names(field.value)

    def convert_names(self, value):
        "Convert the value into list of CSL JSON names."
        assert isinstance(value, list)
        assert len(value) == 0 or isinstance(value[0], bpm.NameParts)
        result = []
        for parts in value:
            name = {}
            if parts.first:
                name["given"] = " ".join(parts.first)
            if parts.last:
                name["family"] = " ".join(parts.last)
            if parts.von:
                name["non-dropping-particle"] = " ".join(parts.von)
            if parts.jr:
                name["suffix"] = " ".join(parts.jr)
            result.append(name)
        return result

    def convert_date(self, year, month, day=None):
        "Convert year, month and day to a CSL JSON date."
        date = [year]
        if month:
            try:
                if not (1 <= int(month) <= 12):
                    raise ValueError
            except ValueError:
                parts = month.split("#")  # Paperpile representation of month-day.
                if len(parts) == 2 and parts[1]:
                    month = MONTHS[parts[1].strip().casefold()]
                    day = int("".join([c for c in parts[0] if c in string.digits]))
                elif len(parts) == 1 and parts[0]:
                    month = MONTHS[parts[0].strip().casefold()]
                else:
                    pass  # Let the month value be as-is.
        if month:
            date.append(str(month))
            if day:
                date.append(str(day))
        return {"date-parts": [date]}
