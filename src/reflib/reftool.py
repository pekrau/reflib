"Command-line tool to handle references files."

import pathlib

import click

from . import utils
from . import __version__
from .library import Library
from .styling import DefaultStyling


@click.command
@click.help_option("--help", "-h")
@click.version_option(version=__version__)
@click.option(
    "-V", "--validate", is_flag=True, help="Validate against the CSL JSON schema."
)
@click.option(
    "-C",
    "--check",
    is_flag=True,
    help="Check if fields id, title, author have no value.",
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
    help=f"Single references file (BibTex, RIS, CSL JSON), or directory containing references files.",
)
def cli(path, validate=False, check=False, no_patches=False, outputpath=None):
    total_timer = utils.Timer()
    library = Library()
    styling = DefaultStyling()
    if path.is_dir():
        library.read_directory(path, patches=not no_patches)
    else:
        try:
            library.read_file(path, patches=not no_patches)
        except ValueError as error:
            raise click.UsageError(str(error))
    for filepath, ids in sorted(library.get_sources().items()):
        if path.is_dir():
            relfilepath = filepath.relative_to(path)
        else:
            try:
                relfilepath = filepath.relative_to(pathlib.Path.cwd())
            except ValueError:
                relfilepath = filepath
        click.echo(f"Read {len(ids)} references in '{relfilepath}' in {total_timer}.")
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
                if not reference.get("author"):
                    raise KeyError("missing author")
            except KeyError as error:
                click.echo(
                    f"{error}: {reference.get('id', '-')} {styling.get_record_text(reference)}"
                )
    if outputpath:
        timer = utils.Timer()
        library.write(outputpath)
        click.echo(f"Wrote '{filepath}' in {timer}.")


if __name__ == "__main__":
    cli()
