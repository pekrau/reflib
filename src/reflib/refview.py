"CLI to view references in files in a directory."

import pathlib

import click

from . import utils
from .refedit import Browser


@click.command
@click.help_option("--help", "-h")
@click.version_option(version=utils.get_version())
@click.argument(
    "dirpath",
    type=click.Path(
        exists=True,
        file_okay=False,
        dir_okay=True,
        resolve_path=True,
        path_type=pathlib.Path,
    ),
    help=f"Directory containing references files (BibTeX, RIS, CSL JSON).",
)
def cli(dirpath):
    "CLI to view references in files in a directory."
    app = Browser(dirpath, write_access=False)
    app.run()


if __name__ == "__main__":
    cli()
