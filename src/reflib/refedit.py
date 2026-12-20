"View and edit references in files in a directory."

import copy
import json
import pathlib
import os
import sys
import time

import click
import jsonpointer
import pyperclip

from textual import on, work
from textual.app import App
from textual.screen import Screen, ModalScreen
from textual.reactive import reactive
from textual.containers import Vertical, Horizontal
from textual.widgets import (
    Header,
    Footer,
    Static,
    Label,
    Tree,
    Input,
    Button,
    DataTable,
    TextArea,
    MarkdownViewer,
)

from . import __version__
from .library import Library
from .styling import DefaultStyling

MAX_ID = 20
MAX_CITATION = 30
MAX_STRING = 100
ADDITIONAL_FILENAME = "additional.json"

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
    "PMID",
    "PMCID",
]
NOTE_FIELD = "custom/reflib/note"
TEXT_FIELDS = [
    "abstract",
]
GENERAL_FIELDS = ["language", "keyword", "abstract", "note", "medium"]


class ReferenceViewer(Screen):
    "Display a reference and allow editing of fields."

    CSS = """
Button { margin: 0 4; }
#actions { height: 3; }
#note_header { height: 1; margin: 1 0 0 0; }
MarkdownViewer { border: solid green; }
"""

    BINDINGS = [
        ("t", "toc", "Note TOC"),
    ]

    recompose_flag = reactive(0, recompose=True)

    def __init__(self, reference):
        super().__init__()
        self.reference = reference
        self.original_reference = copy.deepcopy(reference)

    def compose(self):
        yield Header()
        yield Footer()
        if self.app.write_access:
            yield Horizontal(
                Button(
                    "Save",
                    id="save",
                    variant="success",
                    disabled=self.original_reference == self.reference,
                ),
                Button("Cancel", id="cancel"),
                id="actions",
            )
        else:
            yield Button("Cancel", id="cancel")
        tree = Tree(f'{self.reference["id"]} ({self.reference["type"]})')
        tree.root.expand()
        tree.root.add_leaf(f"{self.markup('title')}title:[/] {self.reference['title']}", data="title")
        for person_key in PERSON_KEYS:
            node = tree.root.add(f"{self.markup(person_key)}{person_key}[/]", data=person_key, expand=True)
            for pos, person in enumerate(self.reference.get(person_key, [])):
                parts = [person.get(key) for key in PERSON_FIELDS]
                parts = [p for p in parts if p is not None]
                node.add_leaf(", ".join(parts), f"{person_key}/{pos}")
        if self.reference["type"] == "article-journal":
            for key in JOURNAL_FIELDS:
                tree.root.add_leaf(
                    f"{self.markup(key)}{key}:[/] {self.reference.get(key) or ""}", data=key
                )
        elif self.reference["type"] == "book":
            for key in BOOK_FIELDS:
                tree.root.add_leaf(
                    f"{self.markup(key)}{key}:[/] {self.reference.get(key) or ""}", data=key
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
        value = self.reference.get("custom", {}).get("reflib", {}).get("note", "")
        markup = "[dim]" if value == self.original_reference.get("custom", {}).get("reflib", {}).get("note", "") else "[bold on purple]"
        self.markdown = MarkdownViewer(value, show_table_of_contents=False)
        yield Vertical(
            Horizontal(
                Button(
                    f"{markup} Note [/]", id="note", compact=True, disabled=not self.app.write_access
                ),
                id="note_header",
            ),
            self.markdown,
        )

    def markup(self, key):
        "Return the markup to use for a field: denote changed with bold, else dim."
        return "[dim]" if self.original_reference.get(key) == self.reference.get(key) else "[bold on purple]"

    def on_mount(self):
        self.sub_title = self.reference["id"]

    @on(Tree.NodeSelected)
    def edit_field(self, event):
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

    def check_changed(self, yes):
        if yes:
            self.recompose_flag += 1

    def on_button_pressed(self, event):
        if event.button.id == "save":
            event.stop()
            self.dismiss(True)
        elif event.button.id == "cancel":
            event.stop()
            self.dismiss(False)
        elif event.button.id == "note":
            self.app.push_screen(
                TextEditor(self.reference, NOTE_FIELD), self.check_changed
            )

    def action_toc(self):
        self.markdown.show_table_of_contents = not self.markdown.show_table_of_contents


class FieldEditor(ModalScreen):
    "Abstract editor for a field."

    CSS = """
Button { margin: 0 2; }
#buttons { height: 3; }
"""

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

    def compose(self):
        yield Header()
        yield Footer()
        try:
            self.value = jsonpointer.resolve_pointer(self.reference, f"/{self.key}")
        except jsonpointer.JsonPointerException:
            self.value = ""
        yield Vertical(
            Horizontal(
                Button("Save", id="save", variant="success"),
                Button("Cancel", id="cancel"),
                id="buttons",
            ),
            Input(value=str(self.value) or "", placeholder=self.key),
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

    def compose(self):
        yield Header()
        yield Footer()
        try:
            self.value = jsonpointer.resolve_pointer(self.reference, f"/{self.key}")
        except jsonpointer.JsonPointerException:
            self.value = ""
        textarea = TextArea(text=self.value or "", placeholder=self.key)
        if self.key == NOTE_FIELD:
            textarea.language = "markdown"
        yield Vertical(
            Horizontal(
                Button("Save", id="save", variant="success"),
                Button("Cancel", id="cancel"),
                id="buttons",
            ),
            textarea,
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

    def compose(self):
        yield Header()
        yield Footer()
        try:
            self.person = jsonpointer.resolve_pointer(self.reference, f"/{self.key}")
            if isinstance(self.person, list):
                self.person = {}  # Indicates adding to current list of persons.
        except jsonpointer.JsonPointerException:
            self.person = {}  # Indicates adding to current list of persons.
        assert isinstance(self.person, dict)
        yield Vertical(
            Horizontal(
                Button("Save", id="save", variant="success"),
                Button("Delete", id="delete", variant="error"),
                Button("Cancel", id="cancel"),
                id="buttons",
            ),
            *[
                Input(id=key, value=self.person.get(key) or "", placeholder=key)
                for key in PERSON_FIELDS
            ],
        )

    def save(self):
        role = self.key.split("/")[0]
        current = self.reference.get(role, [])

        data = {}  # Collect the non-empty field values.
        for key in PERSON_FIELDS:
            value = self.query_one(f"#{key}").value
            if value:
                data[key] = value

        if self.person:  # Existing person.
            if data:  # There is data; modify person.
                for key, value in data.items():
                    jsonpointer.set_pointer(
                        self.reference, f"/{role}/{key}", value, create=True
                    )
            else:  # No data; delete person.
                current.remove(self.person)
                if current:
                    jsonpointer.set_pointer(self.reference, f"/{role}", current)
                else:
                    self.reference.pop(role, None)
        elif data:  # New person.
            current.append(data)
            jsonpointer.set_pointer(self.reference, f"/{role}", current, create=True)
        self.dismiss(True)

    def delete(self):
        role, number = self.key.split("/")
        current = self.reference.get(role, [])
        current.pop(int(number))
        if current:
            jsonpointer.set_pointer(self.reference, f"/{role}", current)
        else:
            self.reference.pop(role, None)
        self.dismiss(True)


class DateEditor(FieldEditor):
    "Editor for date; range of dates not currently implemented."

    def compose(self):
        yield Header()
        yield Footer()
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
        yield Vertical(
            Horizontal(
                Button("Save", id="save", variant="success"),
                Button("Delete", id="delete", variant="error"),
                Button("Cancel", id="cancel"),
                id="buttons",
            ),
            Input(id="year", value=year, placeholder=f"{self.key} year"),
            Input(id="month", value=month, placeholder=f"{self.key} month"),
            Input(id="day", value=day, placeholder=f"{self.key} day"),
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


class Browser(App):
    "App for viewing and editing references in files in a directory."

    CSS = """
Button { margin: 0 2; }
DataTable {margin: 0 0 3 0; }
#search { border: solid cyan; margin: 0 1; }
"""

    BINDINGS = [
        ("i", "copy_id", "Copy id"),
    ]

    def __init__(self, refdir, validate, write_access=True):
        super().__init__()
        assert isinstance(refdir, pathlib.Path)
        self.refdir = refdir
        self.write_access = write_access
        self.validate = validate
        # XXX Tried this in async to show loading, but couldn't get it to work.
        self.library = Library(DefaultStyling())
        self.library.read_directory(self.refdir)

    def compose(self):
        yield Header()
        yield Footer()
        yield Vertical(
            Input(placeholder="Search...", id="search"),
            DataTable(),
        )

    def on_mount(self):
        self.title = "refedit" if self.write_access else "refview"
        self.sub_title = f"{len(self.library)} references"
        self.load_table()

    @work(thread=True, exclusive=True)
    @on(Input.Changed)
    async def load_table(self):
        table = self.query_one(DataTable)
        # XXX For some reason, this has no effect when called the first time.
        self.call_from_thread(setattr, table, "loading", True)
        table.clear()
        table.add_columns("id", "citation", "title")
        table.cursor_type = "row"
        table.fixed_columns = 2
        styling = self.library.styling
        references = self.library.references()  # Sorted according to styling citation.
        if term := self.query_one(Input).value.casefold():
            result = []
            for reference in references:
                if term in reference["id"].casefold():
                    result.append(reference)
                elif term in styling.get_citation_text(reference).casefold():
                    result.append(reference)
                elif term in styling.get_record_text(reference).casefold():
                    result.append(reference)
                elif term in reference.get("keyword", "").casefold():
                    result.append(reference)
                elif (
                    term
                    in reference.get("custom", {})
                    .get("reflib", {})
                    .get("note", "")
                    .casefold()
                ):
                    result.append(reference)
            references = result
        self.row_reference_id = {}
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
        self.call_from_thread(setattr, table, "loading", False)

    @on(DataTable.RowSelected)
    def row_selected(self, event):
        reference = self.app.library[self.row_reference_id[event.cursor_row]]
        self.push_screen(ReferenceViewer(reference), self.save)

    def on_button_pressed(self, event):
        if event.button.id == "save":
            self.save()
        elif event.button.id == "exit":
            self.save()
            self.exit()

    def action_copy_id(self):
        "Copy the id if the current reference to the clipboard."
        table = self.query_one(DataTable)
        pyperclip.copy(self.row_reference_id[table.cursor_row])

    def save(self, changed=False):
        "Save all changes."
        if not changed:
            return
        self.library.save(self.refdir / ADDITIONAL_FILENAME)
        self.query_one(DataTable).loading = True
        self.load_table()


@click.command
@click.help_option("--help", "-h")
@click.version_option(version=__version__)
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
    help=f"Directory containing references files (BibTex, RIS, CSL JSON).",
)
def cli(dirpath, validate):
    app = Browser(dirpath, validate, write_access=True)
    app.run()


if __name__ == "__main__":
    cli()
