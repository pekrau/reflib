"Command-line tool to handle references files."

import pathlib

import click

from . import utils
from .library import Library
from .styling import DefaultStyling


@click.command
@click.help_option("-h", "--help")
@click.version_option(version=utils.get_version())
@click.option(
    "-V", "--validate", is_flag=True, help="Validate against the CSL JSON schema."
)
@click.option(
    "-C",
    "--check",
    is_flag=True,
    help="Check that the fields id, title, author/editor and issued have values.",
)
@click.option(
    "--no-patches", is_flag=True, help="Do not apply patches files to the data."
)
@click.option(
    "-o",
    "--outputpath",
    type=click.Path(resolve_path=True, path_type=pathlib.Path),
    help="Write out the references to a CSL JSON file.",
)
@click.argument(
    "path",
    type=click.Path(exists=True, resolve_path=True, path_type=pathlib.Path),
    help=f"Single references file (BibTeX, RIS, CSL JSON), or directory containing references files.",
)
def cli(path, validate=False, check=False, no_patches=False, outputpath=None):
    "Command-line tool to handle references files."
    total_timer = utils.Timer()
    library = Library()
    styling = DefaultStyling()
    timer = utils.Timer()
    if path.is_dir():
        library.read_directory(path, patches=not no_patches)
    else:
        try:
            library.read_file(path, patches=not no_patches)
        except ValueError as error:
            raise click.UsageError(str(error))
    click.echo(f"Read {len(library)} references in {timer}.")
    for filepath, ids in sorted(library.get_sources().items()):
        if path.is_dir():
            relfilepath = filepath.relative_to(path)
        else:
            try:
                relfilepath = filepath.relative_to(pathlib.Path.cwd())
            except ValueError:
                relfilepath = filepath
        click.echo(f"{len(ids)} references in '{relfilepath}'.")
    if validate:
        timer = utils.Timer()
        click.echo("Validating...", nl=False)
        library.validate()
        click.echo(f" OK in {timer}.")
    if check:
        for reference in library:
            try:
                if not reference.get("id"):
                    raise KeyError("missing id")
                if not reference.get("title"):
                    raise KeyError("missing title")
                if not (reference.get("author") or reference.get("editor")):
                    raise KeyError("missing author/editor")
                if issued := reference.get("issued"):
                    if date_parts := issued.get("date-parts"):
                        if len(date_parts) < 1 or len(date_parts[0]) < 1:
                            raise KeyError("missing year in issued date-parts")
                    else:
                        raise KeyError("missing issues date-parts")
                else:
                    raise KeyError("missing issued")
                if reference.get("type") == "article-journal":
                    if not reference.get("container-title") or reference.get("container-title-short"):
                        raise KeyError("missing container-title for article-journal")
            except KeyError as error:
                click.echo(
                    f"{error}: {reference.get('id', '-')} {styling.get_record_text(reference)}"
                )
    if outputpath:
        timer = utils.Timer()
        library.write(outputpath)
        click.echo(f"Wrote '{filepath}' in {timer}.")

    click.echo(f"Total CPU time {total_timer}")


if __name__ == "__main__":
    cli()
