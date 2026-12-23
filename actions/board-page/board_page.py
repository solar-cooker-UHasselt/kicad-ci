"""Write index.html, a page that shows a board's KiBot outputs.

Usage: python3 board_page.py <outputs dir>

Run from the board's folder: the title, revision and layers are read from
<board>.kicad_pcb there. The page shows the images of the default KiBot
config, one at a time, and links its documents. What is missing is left
out. A folder without any known output gets no page. When
GITHUB_REPOSITORY and GITHUB_SHA are set, as in GitHub Actions, the page
links the commit it was built from and, above the title, the owner's
overview at https://<owner>.github.io/. DESCRIPTION, if set, is the line
under the title.
"""

import argparse
import html
import os
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from string import Template

TEMPLATE = Path(__file__).with_name("template.html")
PAGE_NAME = "index.html"


@dataclass(frozen=True)
class Output:
    """An output file of the default KiBot config: <board>-<suffix>."""

    suffix: str
    label: str
    note: str = ""

    def file_name(self, board: str) -> str:
        """Return this output's file name for board."""
        return f"{board}-{self.suffix}"

    @property
    def file_type(self) -> str:
        """Return the file extension, such as pdf."""
        return self.suffix.rsplit(".", 1)[-1]


# In page order. The suffixes match the outputs in default.kibot.yml.
SCHEMATIC = Output("schematic.pdf", "Schematic", "All sheets")
SCHEMATIC_IMAGE = Output("schematic.svg", "Schematic")
IMAGES = (
    Output("render-top.png", "3D top"),
    Output("render-bottom.png", "3D bottom"),
    Output("pcbdraw-top.png", "Drawing top"),
    Output("pcbdraw-bottom.png", "Drawing bottom"),
    SCHEMATIC_IMAGE,
)
OPENS = (
    Output("ibom.html", "Interactive BOM", "Find each part on the board"),
    SCHEMATIC,
    Output("board.pdf", "Board layers", "One page per layer"),
)
DOWNLOADS = (
    Output("bom.csv", "Parts list", "For Eurocircuits"),
    Output("gerbers.zip", "Gerbers", "Newest version, not an order"),
    Output("3d.step", "3D model", "For a CAD program"),
)


@dataclass(frozen=True)
class Board:
    """What the page says about a board, from its .kicad_pcb."""

    title: str
    revision: str = ""
    layers: int = 0

    @classmethod
    def from_pcb(cls, name: str, pcb: str) -> "Board":
        """Read the title block and copper layers from the text of pcb.

        KiCad writes one field per line. Two tabs deep is the title block
        and the layer list. A board without a title is called name.
        """
        fields = dict(
            re.findall(r'^\t\t\((title|date|rev) "(.*)"\)$', pcb, re.M)
        )
        revision = fields.get("rev", "")
        if revision and fields.get("date"):
            revision += f" ({fields['date']})"
        layers = re.findall(r'^\t\t\(\d+ "[^"]+\.Cu" ', pcb, re.M)
        return cls(fields.get("title") or name, revision, len(layers))


@dataclass(frozen=True)
class Source:
    """The GitHub repository and commit a page was built from."""

    repo: str
    sha: str

    @property
    def repo_url(self) -> str:
        """Return the repository's GitHub URL."""
        return f"https://github.com/{self.repo}"

    @property
    def commit_url(self) -> str:
        """Return the commit's GitHub URL."""
        return f"{self.repo_url}/commit/{self.sha}"

    @property
    def overview_url(self) -> str:
        """Return the owner's GitHub Pages site, the overview of boards."""
        owner = self.repo.split("/")[0].lower()
        return f"https://{owner}.github.io/"


def source_from_env(env: Mapping[str, str]) -> Source | None:
    """Return the source GitHub Actions describes in env, if any."""
    repo = env.get("GITHUB_REPOSITORY")
    sha = env.get("GITHUB_SHA")
    if repo and sha:
        return Source(repo, sha)
    return None


def find_board(folder: Path) -> str | None:
    """Return the board name of the first known output in folder."""
    for output in (*IMAGES, *OPENS, *DOWNLOADS):
        matches = sorted(folder.glob(f"*-{output.suffix}"))
        if matches:
            return matches[0].name.removesuffix(f"-{output.suffix}")
    return None


def present(
    folder: Path, board: str, outputs: Sequence[Output]
) -> list[Output]:
    """Return the outputs whose file exists in folder, in order."""
    return [o for o in outputs if (folder / o.file_name(board)).is_file()]


def new_tab_link(href: str, content: str) -> str:
    """Return a link that opens in a new tab. content is HTML."""
    return (
        f'<a href="{html.escape(href)}" target="_blank" rel="noopener">'
        f"{content}</a>"
    )


def render_back(source: Source | None) -> str:
    """Return the link above the title back to the overview, if any."""
    if source is None:
        return ""
    href = html.escape(source.overview_url)
    return f'<nav><a href="{href}">&larr; All boards</a></nav>'


def render_badge(source: Source | None) -> str:
    """Return the live ERC/DRC badge of the board's workflow, if any."""
    if source is None:
        return ""
    image = (
        "https://img.shields.io/github/actions/workflow/status/"
        f"{source.repo}/kibot.yml?branch=main&event=push&label=ERC%2FDRC"
        "&style=flat-square&labelColor=3b4749"
    )
    runs = f"{source.repo_url}/actions/workflows/kibot.yml"
    return new_tab_link(
        runs, f'<img src="{html.escape(image)}" alt="ERC/DRC status">'
    )


def render_views(name: str, title: str, images: Sequence[Output]) -> str:
    """Return the images, each with the thumbnail that selects it.

    The order input, label, figure is what the template's CSS relies on.
    """
    views = []
    for number, image in enumerate(images):
        src = html.escape(image.file_name(name))
        opens = SCHEMATIC if image == SCHEMATIC_IMAGE else image
        full = f'<img src="{src}" alt="{html.escape(title)}, {image.label}">'
        checked = " checked" if number == 0 else ""
        views.append(
            f'<input type="radio" name="view" id="view{number}"{checked}>'
            f'<label for="view{number}">'
            f'<img src="{src}" alt="{image.label}"></label>'
            f"<figure>{new_tab_link(opens.file_name(name), full)}"
            f"<figcaption>{image.label}</figcaption></figure>"
        )
    return "\n".join(views)


def render_group(title: str, links: Sequence[str]) -> str:
    """Return the links as a list under title, nothing without links.

    The template's CSS adds the arrow, by the class of the list.
    """
    if not links:
        return ""
    items = "\n".join(f"<li>{link}</li>" for link in links)
    return f'<h2>{title}</h2>\n<ul class="{title.lower()}">\n{items}\n</ul>'


def file_text(file_type: str, label: str, note: str) -> str:
    """Return the text of a file's link: its type, label and note."""
    return (
        f'<i class="{file_type}">{file_type.upper()}</i>'
        f"<span><b>{label}</b><small>{note}</small></span>"
    )


def render_files(folder: Path, name: str, source: Source | None) -> str:
    """Return the links to what opens, then to what downloads."""
    opens = [
        new_tab_link(
            o.file_name(name), file_text(o.file_type, o.label, o.note)
        )
        for o in present(folder, name, OPENS)
    ]
    if source is not None:
        text = file_text("git", "Source", "KiCad project on GitHub")
        opens.append(new_tab_link(source.repo_url, text))
    downloads = [
        f'<a href="{html.escape(o.file_name(name))}" download>'
        f"{file_text(o.file_type, o.label, o.note)}</a>"
        for o in present(folder, name, DOWNLOADS)
    ]
    groups = (render_group("Open", opens), render_group("Download", downloads))
    return "\n".join(filter(None, groups))


def render_facts(board: Board, source: Source | None) -> str:
    """Return the terms and values that are known. Values are HTML."""
    commit = "Local build"
    if source is not None:
        commit = new_tab_link(source.commit_url, html.escape(source.sha[:7]))
    facts = (
        ("Revision", html.escape(board.revision)),
        ("Layers", str(board.layers or "")),
        ("Built from", commit),
    )
    return "\n".join(
        f"<dt>{term}</dt><dd>{value}</dd>" for term, value in facts if value
    )


def write_page(
    folder: Path, project: Path, source: Source | None, description: str
) -> Path | None:
    """Write the page into folder. Return its path, None if not written.

    project is the folder that holds the board's .kicad_pcb.
    """
    name = find_board(folder)
    if name is None:
        return None
    pcb = project / f"{name}.kicad_pcb"
    text = pcb.read_text(encoding="utf-8") if pcb.is_file() else ""
    board = Board.from_pcb(name, text)

    template = Template(TEMPLATE.read_text(encoding="utf-8"))
    page = template.substitute(
        title=html.escape(board.title),
        description=html.escape(description),
        back=render_back(source),
        badge=render_badge(source),
        views=render_views(name, board.title, present(folder, name, IMAGES)),
        files=render_files(folder, name, source),
        facts=render_facts(board, source),
    )
    path = folder / PAGE_NAME
    path.write_text(page, encoding="utf-8")
    return path


def main(argv: Sequence[str] | None = None) -> int:
    """Write the page for the folder named on the command line."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "outputs", type=Path, help="folder with the KiBot outputs"
    )
    args = parser.parse_args(argv)
    if not args.outputs.is_dir():
        parser.error(f"not a folder: {args.outputs}")

    path = write_page(
        args.outputs,
        Path.cwd(),
        source_from_env(os.environ),
        os.environ.get("DESCRIPTION", ""),
    )
    if path is None:
        print(f"No known outputs in {args.outputs}, no page written")
    else:
        print(f"Wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
