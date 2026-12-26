# seraworkspace.github.io

The site at <https://seraworkspace.github.io/>. GitHub Actions builds it into `dist/`, which is never committed.

| Folder | What it holds |
| --- | --- |
| `site/templates` | The pages, as Jinja templates |
| `site/static` | Styles, scripts, fonts and icons, copied as they are |
| `site/settings.json` | The site address, the repositories and the public IndexNow key |
| `data` | Everything read from a source, with its date: release facts, download counts, team, issues |
| `rendered` | What SeraPlot drew: charts, images and clips |
| `tools/collect` | Reads the sources |
| `tools/stats` | Draws the download charts and writes the badges |
| `tools/scenes` | Draws the images of the home page |
| `tools/pages` | Builds `dist/` |
| `tests` | Tests and their fixtures |

## Build it

```bash
python -m pip install -r requirements.txt
python tools/build.py site
python -m http.server --directory dist
```

`python tools/build.py --help` lists the other steps. `facts`, `counts` and `community` read the sources again. `charts` and `visuals` need `seraplot` installed.

## Workflows

- **Test the site** runs on every pull request and keeps the built site as an artifact.
- **Deploy the site** builds and publishes `main`.
- **Refresh the data** runs every day, saves the new data and publishes it.

No number is typed into a template: it comes from `data`, and a test checks it.
