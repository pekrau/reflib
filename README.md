# reflib

Handle bibliographic data read from BibText, RIS and CSL JSON files,
using CSL JSON as native format. Package and CLI tools.

This implementation was guided by

- [Library Format: Bibliographic and citation record formats](https://libraryformat.com/)
- [The CSE-Style Citation Quick Guide; Name-Year](https://www.csemanual.org/Tools/CSE-Citation-Quick-Guide.html)
- [The Writing Center, U Wisconsin-Madison, CSE Name-Year](https://writing.wisc.edu/handbook/citation/doccse/nameyear/).

# Usage

This software is under development; the API is volatile. No point in providing
documentation until some stability has been reached.

# License

[MIT](https://raw.githubusercontent.com/pekrau/referencesreader/refs/heads/main/LICENSE)

# Software

This code has been lovingly hand-crafted. No AI tools were used in its development.

This package was formerly called `referenceshandler`.

Written in Python https://www.python.org/ using:

- BibTexParser https://bibtexparser.readthedocs.io/en/main/
- jsonschema https://github.com/python-jsonschema/jsonschema
- jsonpatch https://github.com/stefankoegl/python-json-patch
- jsonpointer https://github.com/stefankoegl/python-json-pointer
- Textual https://textual.textualize.io/
- Click https://click.palletsprojects.com/
- pyperclip https://github.com/asweigart/pyperclip
