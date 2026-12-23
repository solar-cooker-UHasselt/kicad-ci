"""Tests for board_page.py.

Run from the repo root: python3 -m unittest discover -s actions/board-page
"""

import tempfile
import unittest
from pathlib import Path

import board_page
from board_page import Board, Source

SOURCE = Source("solar-cooker-UHasselt/kicad-example", "0123456789abcdef")

# The start of a .kicad_pcb, as KiCad 10 writes it
PCB = """(kicad_pcb
\t(version 20260206)
\t(title_block
\t\t(title "Testing station")
\t\t(date "2026-10-18")
\t\t(rev "3.2-dev")
\t)
\t(layers
\t\t(0 "F.Cu" signal)
\t\t(4 "In1.Cu" power)
\t\t(6 "In2.Cu" power)
\t\t(2 "B.Cu" signal)
\t\t(5 "F.Silkscreen" user)
\t)
)
"""


class BoardPageTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def add(self, *names: str) -> None:
        for name in names:
            (self.folder / name).touch()

    def write(
        self, source: Source | None = SOURCE, description: str = ""
    ) -> str:
        path = board_page.write_page(
            self.folder, self.folder, source, description
        )
        self.assertIsNotNone(path)
        return path.read_text(encoding="utf-8")

    def test_no_known_outputs_writes_no_page(self) -> None:
        self.add("notes.txt")
        self.assertIsNone(
            board_page.write_page(self.folder, self.folder, SOURCE, "")
        )
        self.assertFalse((self.folder / "index.html").exists())

    def test_board_name_from_any_known_output(self) -> None:
        self.add("DS3231-schematic.pdf")
        self.assertEqual(board_page.find_board(self.folder), "DS3231")

    def test_shows_only_outputs_that_exist(self) -> None:
        self.add("DS3231-render-top.png", "DS3231-board.pdf")
        page = self.write()
        self.assertIn('src="DS3231-render-top.png"', page)
        self.assertIn('href="DS3231-board.pdf"', page)
        self.assertNotIn("render-bottom", page)
        self.assertNotIn("schematic.pdf", page)

    def test_links_the_bom(self) -> None:
        self.add("DS3231-ibom.html", "DS3231-bom.csv")
        page = self.write()
        self.assertIn('href="DS3231-ibom.html"', page)
        self.assertIn('href="DS3231-bom.csv"', page)

    def test_links_the_gerbers_and_the_3d_model(self) -> None:
        self.add("DS3231-gerbers.zip", "DS3231-3d.step")
        page = self.write()
        self.assertIn('href="DS3231-gerbers.zip"', page)
        self.assertIn('href="DS3231-3d.step"', page)

    def test_groups_what_opens_and_what_downloads(self) -> None:
        self.add("DS3231-board.pdf", "DS3231-3d.step")
        page = self.write()
        opens, downloads = page.index("<h2>Open"), page.index("<h2>Download")
        self.assertLess(opens, page.index("DS3231-board.pdf"))
        self.assertLess(page.index("DS3231-board.pdf"), downloads)
        self.assertIn('<a href="DS3231-3d.step" download>', page[downloads:])
        self.assertIn('<i class="step">STEP</i>', page)

    def test_leaves_out_an_empty_group(self) -> None:
        self.add("DS3231-render-top.png")
        page = self.write(source=None)
        self.assertNotIn("<h2>", page)

    def test_every_link_but_the_overview_opens_in_a_new_tab(self) -> None:
        self.add("DS3231-render-top.png", "DS3231-schematic.pdf")
        page = self.write()
        self.assertEqual(page.count("<a "), page.count('target="_blank"') + 1)

    def test_links_the_overview_above_the_title(self) -> None:
        self.add("DS3231-render-top.png")
        page = self.write()
        link = '<a href="https://solar-cooker-uhasselt.github.io/">'
        self.assertIn(link, page)
        self.assertLess(page.index(link), page.index("<h1>"))

    def test_shows_the_check_badge(self) -> None:
        self.add("DS3231-render-top.png")
        page = self.write()
        self.assertIn(f"{SOURCE.repo}/kibot.yml?branch=main&amp;", page)
        runs = f'href="{SOURCE.repo_url}/actions/workflows/kibot.yml"'
        self.assertIn(runs, page)

    def test_links_the_commit_and_repo(self) -> None:
        self.add("DS3231-render-top.png")
        page = self.write()
        self.assertIn(f"{SOURCE.commit_url}", page)
        self.assertIn(">0123456<", page)
        self.assertIn(f'href="{SOURCE.repo_url}"', page)

    def test_local_build_has_no_github_links(self) -> None:
        self.add("DS3231-render-top.png")
        page = self.write(source=None)
        self.assertIn("Local build", page)
        self.assertNotIn("github.com", page)
        self.assertNotIn("github.io", page)

    def test_first_view_that_exists_is_selected(self) -> None:
        self.add("DS3231-render-bottom.png", "DS3231-pcbdraw-top.png")
        page = self.write()
        self.assertEqual(page.count('type="radio"'), 2)
        self.assertEqual(page.count(" checked"), 1)
        self.assertLess(page.index(" checked"), page.index("render-bottom"))

    def test_schematic_view_opens_the_pdf(self) -> None:
        self.add("DS3231-schematic.svg", "DS3231-schematic.pdf")
        page = self.write()
        self.assertIn('src="DS3231-schematic.svg"', page)
        self.assertNotIn('href="DS3231-schematic.svg"', page)

    def test_shows_the_title_block_and_layers(self) -> None:
        self.add("testing-station-render-top.png")
        pcb = self.folder / "testing-station.kicad_pcb"
        pcb.write_text(PCB, encoding="utf-8")
        page = self.write()
        self.assertIn("<h1>Testing station</h1>", page)
        self.assertIn("<dd>3.2-dev (2026-10-18)</dd>", page)
        self.assertIn("<dd>4</dd>", page)

    def test_without_a_board_file_the_name_is_the_title(self) -> None:
        self.add("DS3231-render-top.png")
        page = self.write()
        self.assertIn("<h1>DS3231</h1>", page)
        self.assertNotIn("Revision", page)
        self.assertNotIn("Layers", page)

    def test_description_is_shown_and_escaped(self) -> None:
        self.add("DS3231-render-top.png")
        page = self.write(description="Clock & <battery>")
        self.assertIn("Clock &amp; &lt;battery&gt;", page)

    def test_board_name_is_escaped(self) -> None:
        self.add("A&B-render-top.png")
        page = self.write()
        self.assertIn("<title>A&amp;B</title>", page)
        self.assertNotIn("A&B", page)


class BoardTest(unittest.TestCase):
    def test_empty_file_keeps_the_name(self) -> None:
        self.assertEqual(Board.from_pcb("DS3231", ""), Board("DS3231"))

    def test_revision_without_a_date(self) -> None:
        pcb = '\t(title_block\n\t\t(rev "1.1")\n\t)\n'
        self.assertEqual(Board.from_pcb("DS3231", pcb).revision, "1.1")

    def test_date_without_a_revision_is_left_out(self) -> None:
        pcb = '\t(title_block\n\t\t(date "2026-10-18")\n\t)\n'
        self.assertEqual(Board.from_pcb("DS3231", pcb).revision, "")


class SourceFromEnvTest(unittest.TestCase):
    def test_both_variables_set(self) -> None:
        env = {"GITHUB_REPOSITORY": "org/repo", "GITHUB_SHA": "abc"}
        self.assertEqual(
            board_page.source_from_env(env), Source("org/repo", "abc")
        )

    def test_missing_variable(self) -> None:
        env = {"GITHUB_REPOSITORY": "org/repo"}
        self.assertIsNone(board_page.source_from_env(env))


if __name__ == "__main__":
    unittest.main()
