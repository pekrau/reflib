"Reference styling classes."

import string


class BaseStyling:
    """Abstract class for styling citations and references.
    This class must be inherited and implemented for a specific reference style.
    """

    def get_citation(self, reference):
        "Generate tokens building the citation given the reference."
        raise NotImplemented

    def get_citation_text(self, reference):
        "Return the text-only citation tokens joined together."
        return "".join(
            [t for t in self.get_citation(reference) if not t.startswith("__")]
        )

    def get_record(self, reference):
        "Generate tokens building the bibliographic record for the given reference."
        raise NotImplemented

    def get_record_text(self, reference):
        "Return the text-only record tokens joined together."
        return "".join(
            [t for t in self.get_record(reference) if not t.startswith("__")]
        )

    def get_authors(self, reference):
        "Get the list of authors from `author`, or `editor` or Anon."
        return reference.get("author", reference.get("editor", [{"family": "Anon"}]))

    def get_family_name(self, author):
        "Return the family name, with non-dropping particle if present."
        if particle := author.get("non-dropping-particle"):
            return f'{particle} {author["family"]}'
        else:
            return author["family"]

    def get_full_name(
        self,
        author,
        family_first=True,
        family_first_delimiter=" ",
        givens_initial=True,
        given_first_full=False,
    ):
        "Return the full name, specified by the flags."
        if particle := author.get("non-dropping-particle"):
            family = f'{particle} {author["family"]}'
        elif not family_first and (particle := author.get("dropping-particle")):
            family = f'{particle} {author["family"]}'
        else:
            family = author["family"]
        if suffix := author.get("suffix"):
            family += f" {suffix}"
        givens = author.get("given", "").split()
        if givens_initial:
            if given_first_full:
                start = 1
            else:
                start = 0
            for pos, given in enumerate(givens[start:], start=start):
                parts = given.split("-")
                givens[pos] = "".join([p.upper()[0] for p in parts])
        given = "".join(givens)
        if family_first:
            if given:
                return f"{family}{family_first_delimiter}{given}"
            else:
                return family
        else:
            return f"{given} {family}"

    def get_isbn(self, reference):
        "Return the ISBN, if any."
        try:
            isbn = reference["ISBN"]
        except KeyError:
            return None
        isnb = isbn.replace("-", "")
        if len(isbn) == 9:
            isbn = "0" + isbn
        return isbn

    def get_year(self, reference, original=True, bc=True):
        """Return the year of the publication.
        - If `original` is True, try `original-date` if available, else from `issued`.
          Otherwise always from `issued`.
        - If `bc` is True, render negative year as `yearBC` and positive year less
          than 1000 as `yearAD`. Otherwise as an integer with a minus when negative.
        """
        try:
            if original:
                date = reference.get("original-date") or reference["issued"]
            else:
                date = reference["issued"]
        except KeyError:
            return "unknown"
        year = date["date-parts"][0][0]
        if bc:
            try:
                year = int(year)
            except ValueError:  # Give up; return as-is.
                pass
            else:
                if year < 0:
                    year = f"{-year}BC"
                elif year < 1000:
                    year = f"{year}AD"
        return str(year)

    def get_date(self, reference):
        "Return the `issued` date of the publication in ISO format."
        try:
            parts = reference["issued"]["date-parts"][0]
        except KeyError, IndexError:
            return ""
        result = []
        if len(parts) >= 1:
            result.append(str(parts[0]))
        if len(parts) >= 2:
            try:
                result.append(f"{int(parts[1]):2d}")
            except ValueError:
                result.append(parts[1])
        if len(parts) >= 3:
            try:
                result.append(f"{int(parts[2]):2d}")
            except ValueError:
                result.append(parts[2])
        return "-".join(result)

    def get_container_title(self, reference):
        "Get `container-title-short` if available, else `container-title`."
        try:
            return reference.get("container-title-short") or reference["container-title"]
        except KeyError:
            return "unknown"

    def sort_references(self, references):
        """Sort the list of references in-place by the citation for each reference.
        A citation suffix is stored for a reference if required.
        """
        raise NotImplementedError


class DefaultStyling(BaseStyling):
    """Default reference styling; approximates the CSE Name-Year specification.
    See https://www.csemanual.org/Tools/CSE-Citation-Quick-Guide.html
    and https://writing.wisc.edu/handbook/citation/doccse/nameyear/
    """

    def __init__(self):
        self.citation_suffix = {}

    def get_citation(self, reference):
        "Generate tokens building the citation given the reference."
        authors = self.get_authors(reference)
        if len(authors) == 1:
            name = self.get_family_name(authors[0])
        elif len(authors) == 2:
            name = f"{self.get_family_name(authors[0])} and {self.get_family_name(authors[1])}"
        else:
            name = f"{self.get_family_name(authors[0])} et al."
        suffix = self.citation_suffix.get(reference["id"], "")
        yield f"{name} {self.get_year(reference)}{suffix}"

    def get_record(self, reference):
        "Generate tokens building the bibliographic record for the given reference."
        authors = self.get_authors(reference)
        yield self.get_full_name(authors[0])
        for author in authors[1:]:
            yield ", "
            if author is authors[-1]:
                yield "and "
            yield self.get_full_name(author)
        yield ". "
        yield self.get_year(reference, original=True)
        yield ". "
        match reference["type"]:
            case "book":
                yield from self.get_reference_book(reference)
            case "article-journal":
                yield from self.get_reference_article_journal(reference)
            case _:
                yield reference["title"].rstrip(".")
                yield ". "

    def get_reference_book(self, reference):
        "Generate tokens for the rest of the reference for a book."
        yield "__italic__"
        yield reference["title"].rstrip(".")
        yield "__italic__"
        yield "."
        publisher = reference.get("publisher")
        if place := reference.get("publisher-place"):
            yield " "
            yield place
            if publisher:
                yield ": "
                yield publisher
                yield "."
        elif publisher:
            yield " "
            yield publisher
            yield "."
        original_year = self.get_year(reference, original=True)
        if original_year != self.get_year(reference, original=False):
            yield f" {original_year}."

    def get_reference_article_journal(self, reference):
        "Generate tokens for the rest of the reference for an article-journal."
        yield reference["title"].rstrip(".")
        yield ". "
        yield "__italic__"
        yield self.get_container_title(reference).rstrip(".")
        yield "."
        yield "__italic__"
        if volume := reference.get("volume"):
            yield " "
            yield volume
            if issue := reference.get("issue"):
                yield "("
                yield issue
                yield ")"
            if page := reference.get("page"):
                yield ":"
                yield page
            yield "."

    def sort_references(self, references):
        """Sort the list of references in-place by the citation (case insensitive)
        for each reference. A citation suffix is stored for the reference if required.
        """
        self.citation_suffix = {}
        lookup = {}
        for reference in references:
            lookup.setdefault(self.get_citation_text(reference), []).append(reference)
        for refs in lookup.values():
            if len(refs) > 1:
                # Sort by tuple of date and title; should be stable.
                refs.sort(key=lambda r: (self.get_date(r), r["title"]))
                # Surely never more than 26 citation suffixes required?
                for suffix, ref in zip(string.ascii_lowercase, refs):
                    self.citation_suffix[ref["id"]] = suffix
        # Sort in-place.
        references.sort(key=lambda r: self.get_citation_text(r).casefold())
