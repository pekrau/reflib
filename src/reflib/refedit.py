"CLI to view and edit references in files in a directory."

import copy
import json
import pathlib
import os
import sys
import time

import click
import jsonpointer
import pyperclip

from textual import on
from textual.app import App
from textual.screen import Screen, ModalScreen
from textual.reactive import reactive
from textual.containers import Vertical, Horizontal, Grid, Container
from textual.widgets import (
    Header,
    Footer,
    Static,
    Label,
    Tree,
    Input,
    Button,
    Link,
    DataTable,
    TextArea,
    MarkdownViewer,
    Select,
)

from . import utils
from .library import Library
from .styling import DefaultStyling

MAX_ID = 20
MAX_CITATION = 30
MAX_STRING = 100
MANUAL_FILENAME = "manual.json"

TYPES = ["article-journal", "book", "webpage", "chapter", "collection", "paper-conference", "report", "thesis", "manuscript", "software", "personal-communication"]

DOI_HREF = "https://doi.org/{doi}"
PMID_HREF = "https://pubmed.ncbi.nlm.nih.gov/{pmid}"
ISBN_HREF = "https://isbnsearch.org/isbn/{isbn}"

PERSON_KEYS = [
    "author",
    "editor",
]
PERSON_FIELDS = [
    "family",
    "given",
    "dropping-particle",
    "non-dropping-particle",
    "suffix",
    "comma-suffix",
    "static-ordering",
    "literal",
    "parse-names",
]
JOURNAL_FIELDS = [
    "container-title",
    "container-title-short",
    "volume",
    "issue",
    "page",
]
BOOK_FIELDS = [
    "edition",
    "number-of-pages",
    "publisher",
    "publisher-place",
]
DATE_FIELDS = [
    "issued",
    "accessed",
    "original-date",
]
IDENTIFIER_FIELDS = [
    "URL",
    "ISBN",
    "ISSN",
    "DOI",
    "PMID",
    "PMCID",
]
REMARKS_FIELD = "custom/reflib/remarks"
TEXT_FIELDS = [
    "abstract",
    "note",
]
GENERAL_FIELDS = ["language", "keyword", "abstract", "note", "medium",]


class ReferenceViewer(Screen):
    "Display a reference and allow editing of fields."

    CSS = """
MarkdownViewer { border: solid green; }

#remarks_header { align: left middle; height: 1; }
    """

    BINDINGS = [
        ("c", "clipboard", "Clipboard"),
    ]

    recompose_flag = reactive(0, recompose=True)

    def __init__(self):
        super().__init__()
        self.reference = self.app.current_reference
        self.original_reference = copy.deepcopy(self.reference)
        self.current_node_key = None

    def compose(self):
        buttons = []
        if self.app.write_access:
            buttons.append(
                Button(
                    "Save",
                    id="save",
                    variant="success",
                    disabled=self.original_reference == self.reference,
                )
            )
        buttons.append(Button("Cancel", id="cancel"))
        if url := self.reference.get("URL"):
            buttons.append(Container(Link("URL", url=url), classes="link"))
        if doi := self.reference.get("DOI"):
            buttons.append(
                Container(Link("DOI", url=DOI_HREF.format(doi=doi)), classes="link")
            )
        if pmid := self.reference.get("PMID"):
            buttons.append(
                Container(Link("PMID", url=PMID_HREF.format(pmid=pmid)), classes="link")
            )
        if isbn := self.reference.get("ISBN"):
            buttons.append(
                Container(Link("ISBN", url=ISBN_HREF.format(isbn=isbn)), classes="link")
            )
        yield Header()
        yield Footer()
        yield Horizontal(*buttons, classes="row")
        tree = Tree(f'{self.reference["id"]} ({self.reference["type"]})')
        tree.root.expand()
        tree.root.add_leaf(
            f"{self.markup('title')}title:[/] {self.reference.get('title', '')}",
            data="title",
        )
        for person_key in PERSON_KEYS:
            node = tree.root.add(
                f"{self.markup(person_key)}{person_key}[/]",
                data=person_key,
                expand=True,
            )
            for pos, person in enumerate(self.reference.get(person_key, [])):
                parts = [person.get(key) for key in PERSON_FIELDS]
                parts = [p for p in parts if p is not None]
                node.add_leaf(", ".join(parts), f"{person_key}/{pos}")
        type = self.reference.get("type")
        if type == "article-journal":
            fields = JOURNAL_FIELDS
        elif type == "book":
            fields = BOOK_FIELDS
        else:
            fields = JOURNAL_FIELDS + BOOK_FIELDS
        for key in fields:
            tree.root.add_leaf(
                f"{self.markup(key)}{key}:[/] {self.reference.get(key) or ""}",
                data=key,
            )
        for key in DATE_FIELDS:
            try:
                field = self.reference[key]
                value = [f"{int(p):02d}" for p in field["date-parts"][0]]
                value = "-".join(value)
            except KeyError:
                value = ""
            tree.root.add_leaf(f"{self.markup(key)}{key}:[/] {value}", data=key)
        for key in GENERAL_FIELDS:
            value = self.reference.get(key) or ""
            if len(value) > MAX_STRING:
                value = value[:MAX_STRING] + "..."
            tree.root.add_leaf(f"{self.markup(key)}{key}:[/] {value}", data=key)
        for key in IDENTIFIER_FIELDS:
            tree.root.add_leaf(
                f"{self.markup(key)}{key}:[/] {self.reference.get(key) or ""}", data=key
            )
        yield tree
        value = self.reference.get("custom", {}).get("reflib", {}).get("remarks", "")
        markup = (
            "[dim]"
            if value
            == self.original_reference.get("custom", {})
            .get("reflib", {})
            .get("remarks", "")
            else "[bold on purple]"
        )
        self.markdown = MarkdownViewer(value, show_table_of_contents=False)
        yield Vertical(
            Horizontal(
                Button(
                    f"{markup} Remarks [/]",
                    id="remarks",
                    compact=True,
                    disabled=not self.app.write_access,
                ),
                Button(
                    "TOC",
                    id="toc",
                    compact=True,
                ),
                classes="row",
                id="remarks_header",
            ),
            self.markdown,
        )

    def markup(self, key):
        "Return the markup to use for a field: denote changed with bold, else dim."
        return (
            "[dim]"
            if self.original_reference.get(key) == self.reference.get(key)
            else "[bold on purple]"
        )

    def on_mount(self):
        self.sub_title = self.reference.get("id", "")
        self.app.set_focus(self.query_one(Tree))

    def on_tree_node_selected(self, event):
        if not self.app.write_access:
            return
        if key := event.node.data:
            if any([key.startswith(person) for person in PERSON_KEYS]):
                editor = PersonEditor
            elif key in DATE_FIELDS:
                editor = DateEditor
            elif key in TEXT_FIELDS:
                editor = TextEditor
            else:
                editor = StringEditor
            self.app.push_screen(editor(self.reference, key), self.check_changed)

    def on_tree_node_highlighted(self, event):
        self.current_node_key = event.node.data

    def check_changed(self, yes):
        if yes:
            self.recompose_flag += 1

    def on_button_pressed(self, event):
        if event.button.id == "save":
            event.stop()
            self.save()
        elif event.button.id == "cancel":
            event.stop()
            self.cancel()
        elif event.button.id == "remarks":
            self.app.push_screen(
                TextEditor(self.reference, REMARKS_FIELD), self.check_changed
            )
        elif event.button.id == "toc":
            self.markdown.show_table_of_contents = not self.markdown.show_table_of_contents

    def save(self):
        if self.reference.get("id"):
            self.dismiss(True)

    def cancel(self, yes=None):
        if self.original_reference == self.reference:  # No change to data; just exit.
            self.dismiss(False)
            return
        if yes:  # Cancel has been confirmed; retrieve original data.
            self.reference.clear()
            self.reference.update(self.original_reference)
            self.dismiss(False)
        elif yes is None:  # Cancel must be confirmed once.
            self.app.push_screen(CancelScreen(), self.action_cancel)
        else:  # Cancel has been declined; just stay in this screen.
            pass

    def action_clipboard(self):
        "Copy the value of the current field to the clipboard."
        if not self.current_node_key:
            return
        try:
            value = jsonpointer.resolve_pointer(self.reference, f"/{self.current_node_key}")
        except jsonpointer.JsonPointerException:
            return
        if any([self.current_node_key.startswith(person) for person in PERSON_KEYS]):
            parts = []
            for pf in ["given", "non-dropping-particle", "family", "suffix"]:
                try:
                    parts.append(value[pf])
                except KeyError:
                    pass
                result = " ".join(parts)
        elif self.current_node_key in DATE_FIELDS:
            parts = []
            for slot in [0, 1, 2]:
                try:
                    parts.append(value["date-parts"][0][slot])
                except (KeyError, IndexError):
                    pass
            result = "-".join(parts)
        else:
            result = value
        pyperclip.copy(result)


class CancelScreen(ModalScreen):
    "Ask really cancel?"

    def compose(self):
        yield Vertical(
            Container(
                Label("Are you sure you want to cancel without saving?"),
                classes="header",
            ),
            Horizontal(
                Button("Yes", id="yes", variant="error"),
                Button("No, stay here", id="no", variant="primary"),
                classes="row",
            ),
            classes="modal",
        )

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "yes":
            self.dismiss(True)
        else:
            self.dismiss(False)


class FieldEditor(ModalScreen):
    "Abstract editor for a field."

    def __init__(self, reference, key):
        super().__init__()
        self.reference = reference
        self.key = key

    def on_button_pressed(self, event):
        if event.button.id == "save":
            event.stop()
            self.save()
        elif event.button.id == "delete":
            event.stop()
            self.delete()
        elif event.button.id == "cancel":
            event.stop()
            self.cancel()
        else:
            raise NotImplemented

    def on_input_submitted(self):
        self.save()

    def save(self):
        raise NotImplemented

    def delete(self):
        raise NotImplemented

    def cancel(self):
        self.dismiss(False)


class StringEditor(FieldEditor):
    "Editor for a simple string field."

    CSS = """
Vertical.modal { height: 12; }

Input {margin: 0 4; }
"""

    def compose(self):
        try:
            self.value = jsonpointer.resolve_pointer(self.reference, f"/{self.key}")
        except jsonpointer.JsonPointerException:
            self.value = ""
        yield Vertical(
            Container(Label(self.key), classes="header"),
            Input(value=str(self.value) or ""),
            Horizontal(
                Button("Save", id="save", variant="success"),
                Button("Cancel", id="cancel"),
                classes="row",
            ),
            classes="modal",
        )

    def save(self):
        value = self.query_one(Input).value.strip()
        if value:
            jsonpointer.set_pointer(self.reference, f"/{self.key}", value, create=True)
        else:
            self.reference.pop(self.key, None)
        self.dismiss(True)


class TextEditor(FieldEditor):
    "Editor for a multi-line text."

    CSS = "Vertical.modal { height: 90h; } TextArea { margin: 0; padding: 0;}"

    def compose(self):
        try:
            self.value = jsonpointer.resolve_pointer(self.reference, f"/{self.key}")
        except jsonpointer.JsonPointerException:
            self.value = ""
        yield Vertical(
            Container(Label(self.key), classes="header"),
            TextArea(
                text=self.value,
                language="markdown" if self.key == REMARKS_FIELD else None,
            ),
            Horizontal(
                Button("Save", id="save", variant="success"),
                Button("Cancel", id="cancel"),
                classes="row",
            ),
            classes="modal",
        )

    def save(self):
        value = self.query_one(TextArea).text.strip()
        if value:
            jsonpointer.set_pointer(self.reference, f"/{self.key}", value, create=True)
        else:
            self.reference.pop(self.key, None)
        self.dismiss(True)


class PersonEditor(FieldEditor):
    "Editor for all parts of the name of a person."

    CSS = "Vertical.modal { height: 38; }"

    def compose(self):
        try:
            self.person = jsonpointer.resolve_pointer(self.reference, f"/{self.key}")
            if isinstance(self.person, list):
                self.person = {}  # Indicates adding to current list of persons.
        except jsonpointer.JsonPointerException:
            self.person = {}  # Indicates adding to current list of persons.
        assert isinstance(self.person, dict)
        parts = self.key.split("/")
        role = parts[0]
        if len(parts) == 2:
            title = f"{role} {int(parts[1])+1}"
        else:
            title = role
        cells = []
        for key in PERSON_FIELDS:
            cells.append(Container(Label(key), classes="row"))
            cells.append(Input(id=key, value=self.person.get(key, "")))
        if self.person:
            buttons = [
                Button("Save", id="save", variant="success"),
                Button("Delete", id="delete", variant="error"),
                Button("Cancel", id="cancel"),
            ]
        else:
            buttons = [
                Button("Save", id="save", variant="success"),
                Button("Cancel", id="cancel"),
            ]
        yield Vertical(
            Container(Label(title), classes="header"),
            Grid(*cells, classes="form"),
            Horizontal(*buttons, classes="row"),
            classes="modal",
        )

    def save(self):
        role = self.key.split("/")[0]
        persons = self.reference.get(role, [])

        data = {}  # Collect the non-empty field values.
        for key in PERSON_FIELDS:
            value = self.query_one(f"#{key}").value.strip()
            if value:
                data[key] = value

        if self.person:  # Existing person.
            if data:  # There is data; modify person.
                jsonpointer.set_pointer(
                    self.reference, f"/{self.key}", data, create=True
                )
            else:  # No data; delete person.
                persons.remove(self.person)
                if persons:
                    jsonpointer.set_pointer(self.reference, f"/{role}", persons)
                else:
                    self.reference.pop(role, None)
        elif data:  # New person.
            persons.append(data)
            jsonpointer.set_pointer(self.reference, f"/{role}", persons, create=True)
        self.dismiss(True)

    def delete(self):
        role, number = self.key.split("/")
        persons = self.reference.get(role, [])
        persons.pop(int(number))
        if persons:
            jsonpointer.set_pointer(self.reference, f"/{role}", persons)
        else:
            self.reference.pop(role, None)
        self.dismiss(True)


class DateEditor(FieldEditor):
    "Editor for date; range of dates not currently implemented."

    CSS = "Vertical.modal { height: 19; }"

    def compose(self):
        try:
            self.value = jsonpointer.resolve_pointer(self.reference, f"/{self.key}")
        except jsonpointer.JsonPointerException:
            self.value = {}
        date = self.value.get("date-parts", [[]])[0]
        try:
            year = date[0]
        except IndexError:
            year = ""
        try:
            month = date[1]
        except IndexError:
            month = ""
        try:
            day = date[2]
        except IndexError:
            day = ""
        if date:
            buttons = [
                Button("Save", id="save", variant="success"),
                Button("Delete", id="delete", variant="error"),
                Button("Cancel", id="cancel"),
            ]
        else:
            buttons = [
                Button("Save", id="save", variant="success"),
                Button("Cancel", id="cancel"),
            ]
        yield Vertical(
            Container(Label(self.key), classes="header"),
            Grid(
                Container(Label("year"), classes="row"),
                Input(id="year", value=year),
                Container(Label("month"), classes="row"),
                Input(id="month", value=month),
                Container(Label("day"), classes="row"),
                Input(id="day", value=day),
                classes="form",
            ),
            Horizontal(*buttons, classes="row"),
            classes="modal",
        )

    def save(self):
        "Save the date field."
        date = []
        year = self.query_one("#year", expect_type=Input).value.strip()
        if year:
            date.append(year)
            month = self.query_one("#month", expect_type=Input).value.strip()
            if month:
                date.append(month)
                day = self.query_one("#day", expect_type=Input).value.strip()
                if day:
                    date.append(day)
        if date:
            self.value["date-parts"] = [date]
        else:
            self.value.pop("date-parts", None)
        if self.value:
            self.reference[self.key] = self.value
        else:
            self.reference.pop(self.key, None)
        self.dismiss(True)

    def delete(self):
        "Delete the date field."
        self.reference.pop(self.key, None)
        self.dismiss(True)


class NewReference(ModalScreen):
    "Get required data for a new reference."

    CSS = "Vertical.modal { height: 23; }"

    def compose(self):
        yield Vertical(
            Container(Label("[bold]New reference[/b]"), classes="header"),
            Grid(
                Container(Label("Type", classes="field"), classes="row"),
                Select([(type, type) for type in TYPES], id="type"),
                Container(Label("Title"), classes="row"),
                Input(id="title"),
                Container(Label("Author family"), classes="row"),
                Input(id="author_family"),
                Container(Label("Issued year"), classes="row"),
                Input(id="issued_year"),
                classes="form",
            ),
            Horizontal(
                Button("Create", id="create", variant="primary"),
                Button("Cancel", id="cancel"),
                classes="row",
            ),
            classes="modal",
        )

    def on_button_pressed(self, event):
        if event.button.id == "create":
            ok = True
            values = {}
            for id in ["type", "title", "author_family", "issued_year"]:
                if value := self.query_one(f"#{id}").value.strip():
                    values[id] = value
                else:
                    self.app.notify(f"Missing {id}", severity="error")
                    ok = False
            if ok:
                self.dismiss(values)
        elif event.button.id == "cancel":
            self.dismiss(False)


class Browser(App):
    "App for viewing and editing references in files in a directory."

    CSS = """
ModalScreen { align: center middle; }

Label {
    margin: 1 2;
    height: 3;
}

Button { margin: 0 4; }

DataTable {margin: 0 0 3 0; }

Vertical.modal {
    align: center middle;
    width: 90%;
    border: thick grey 80%;
    background: $surface;
}

Container.header {
    align: center middle;
    margin: 0 4;
    height: 3;
}

Container.link {
    width: auto;
    padding: 1 2;
}

Container.row {
    align: right middle;
}

Horizontal.header {
    height: 3;
}

Horizontal.row {
    align: center middle;
    margin: 1;
    height: 3;
}

Grid.form {
    grid-size: 2;
    grid-columns: auto 1fr;
}

Input {
    border: solid green;
}

#search {
    width: 80%;
    border: solid green;
    margin: 0 1;
}
"""

    BINDINGS = [
        ("c", "clipboard", "To clipboard"),
        ("q", "quit", "Quit"),
    ]

    def __init__(self, refdir, validate, write_access=True):
        super().__init__()
        assert isinstance(refdir, pathlib.Path)
        self.refdir = refdir
        self.write_access = write_access
        self.validate = validate
        self.library = Library(DefaultStyling())
        self.library.read_directory(self.refdir)
        self.current_reference = None
        self.search_term_length = 0

    def compose(self):
        yield Header()
        yield Footer()
        yield Vertical(
            Horizontal(
                Input(placeholder="Search...", id="search"),
                Button("New", id="new", variant="primary"),
                classes="header",
            ),
            DataTable(),
        )

    def on_mount(self):
        self.title = "refedit" if self.write_access else "refview"
        self.sub_title = f"{len(self.library)} references"
        self.load_table()

    @on(Input.Changed, "#search")
    def load_table(self):
        table = self.query_one(DataTable)
        table.clear()
        table.add_columns("id", "citation", "title")
        table.cursor_type = "row"
        table.fixed_columns = 2
        styling = self.library.styling
        if term := self.query_one(Input).value.strip().casefold():
            references = []
            for reference in self.library:
                if term in reference["id"].casefold():
                    references.append(reference)
                elif term in styling.get_citation_text(reference).casefold():
                    references.append(reference)
                elif term in styling.get_record_text(reference).casefold():
                    references.append(reference)
                elif term in reference.get("keyword", "").casefold():
                    references.append(reference)
                elif (
                    term
                    in reference.get("custom", {})
                    .get("reflib", {})
                    .get("remarks", "")
                    .casefold()
                ):
                    references.append(reference)
        else:
            references = list(self.library)
        styling.sort_references(references)
        self.row_reference_id = {}
        cursor_row = None
        for pos, reference in enumerate(references):
            id = reference["id"]
            if len(id) > MAX_ID:
                id = id[:MAX_ID] + "..."
            citation = styling.get_citation_text(reference)
            if len(citation) > MAX_CITATION:
                citation = citation[:MAX_CITATION] + "..."
            table.add_row(
                id,
                citation,
                reference.get("title", "[no title]"),
            )
            self.row_reference_id[pos] = reference["id"]
            if reference is self.current_reference:
                cursor_row = pos
        if cursor_row is not None:
            table.move_cursor(row=cursor_row)

    @on(DataTable.RowSelected)
    def row_selected(self, event):
        self.current_reference = self.app.library[
            self.row_reference_id[event.cursor_row]
        ]
        self.push_screen(ReferenceViewer(), self.save)

    def on_button_pressed(self, event):
        if event.button.id == "new":
            self.current_reference = {}
            self.push_screen(NewReference(), self.create)

    def action_clipboard(self):
        "Copy the id if the current reference to the clipboard."
        table = self.query_one(DataTable)
        utils.log("original clipboard")
        pyperclip.copy(self.row_reference_id[table.cursor_row])

    def action_quit(self):
        self.app.exit()

    def create(self, data):
        if data:
            reference = {
                "type": data["type"],
                "title": data["title"],
                "author": [{"family": data["author_family"]}],
                "issued": {"date-parts": [[data["issued_year"]]]}
            }
            self.library.add(reference) # This will generate and add the id.
            self.current_reference = reference
            self.push_screen(ReferenceViewer(), self.save)

    def save(self, changed=False):
        "Save all changes."
        if not changed:
            return
        self.library.save(self.refdir / MANUAL_FILENAME)
        self.load_table()


@click.command
@click.help_option("--help", "-h")
@click.version_option(version=utils.get_version())
@click.option("-V", "--validate", is_flag=True, help="Validate CSL JSON data.")
@click.argument(
    "dirpath",
    type=click.Path(
        exists=True,
        file_okay=False,
        dir_okay=True,
        writable=True,
        resolve_path=True,
        path_type=pathlib.Path,
    ),
    help=f"Directory containing references files (BibTeX, RIS, CSL JSON).",
)
def cli(dirpath, validate):
    app = Browser(dirpath, validate, write_access=True)
    app.run()


if __name__ == "__main__":
    cli()
