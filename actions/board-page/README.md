# Board page

Writes `index.html` into the KiBot outputs folder. The page shows one image at a time,
picked with its thumbnail: the 3D renders, the drawings and the first schematic sheet.
Next to it are links to what opens in a new tab (the interactive BOM, the PDFs and the
repository) and to what downloads (the BOM CSV, the Gerbers and the STEP model), each with
its file type. After the description is the ERC/DRC badge of the board's last push to
`main`, from shields.io. Above the title is a link back to the overview of all boards,
<https://solar-cooker-uhasselt.github.io/>. The page shows the newest version, an order is
made from a release. It has no JavaScript and is always dark, in the interactive BOM's
colours. Called by the reusable workflow
`.github/workflows/kibot.yml`, after KiBot.

| Input     | Default   | What it is                                             |
| --------- | --------- | ------------------------------------------------------ |
| `outputs` | `outputs` | Folder with the KiBot outputs, the page goes there too |

What the page says about the board, each left out when it is missing:

| On the page               | Where it comes from                    |
| ------------------------- | -------------------------------------- |
| Title, revision, its date | The title block of `<board>.kicad_pcb` |
| Layers                    | The copper layers in the same file     |
| Description               | The repository's description on GitHub |
| Built from                | The commit of the run                  |

Without a title in the title block, the board's file name is the title. To add an image
or a document, add a line to `IMAGES`, `OPENS` or `DOWNLOADS` in `board_page.py`.

The page is [`template.html`](template.html), filled in by
[`board_page.py`](board_page.py). Its unit tests are `test_board_page.py`, run by
`just test` in the repo root. Publishing the page is the `pages.yml` workflow, see the
top README.
