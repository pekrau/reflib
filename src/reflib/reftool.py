"Command-line tool to handle references files."

import pathlib
import time

import click

from . import __version__
from .library import Library
from .styling import DefaultStyling


@click.command
@click.help_option("--help", "-h")
@click.version_option(version=__version__)
@click.option("-V", "--validate", is_flag=True, help="Validate against the CSL JSON schema.")
@click.option("--no-patches", is_flag=True, help="Do not apply patches files to the data.")
@click.option("-o", "--outputpath", type=click.Path(resolve_path=True, path_type=pathlib.Path), help="Write out the references to a CSL JSON file.")
@click.argument(
    "path",
    type=click.Path(exists=True, resolve_path=True, path_type=pathlib.Path),
    help=f"Single reference file (BibTex, RIS, CSL JSON), or irectory containing references files.",
)
def cli(path, validate=False, no_patches=False, outputpath=None):
    total_timer = Timer()
    library = Library(styling=DefaultStyling())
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
        click.echo(f"Read {len(ids)} references in '{relfilepath}' in {total_timer}")
    if validate:
        timer = Timer()
        library.validate()
        click.echo(f"Validated in {timer}")
    if outputpath:
        timer = Timer()
        library.write(outputpath)
        click.echo(f"Wrote '{filepath}' in {timer}")


class Timer:
    "CPU timer."

    def __init__(self):
        self.start = time.perf_counter()

    def __str__(self):
        return f"{round(1000 * (time.perf_counter() - self.start))} ms"


if __name__ == "__main__":
    cli()
