Visual Library Diff
===================

This directory contains a script that produces HTML-formatted diffs between two symbol or footprint libraries. For every
footprint or for every symbol it generates a single HTML file that contains:

* A textual diff of the library item's S-Expression source code.
* A render generated using `kicad-cli`.
* A visual diff between old and new version.
* For footprints, a slightly inaccurate preview with selectable layer visibility.

All renders are draggable and zoomable.

Command-line usage
------------------

```
usage: html_diff.py [-h] [-n ONLY_NAMES] [-u] [-s SCREENSHOT_DIR] [-o OUTPUT]
                    [base] path

html-diff.py generates a visual, HTML-formatted diff between two libraries. It
outputs one file per library item into a folder named after the library with
suffix ".diff". Included in the diff are: * An S-Expression diff * A visual
diff * A render using kicad-cli * For footprints: A layer-by-layer preview If
kicad-cli is not in PATH, you can give its location by setting the KICAD_CLI
environment variable.

positional arguments:
  base                  Old version to compare against. Format:
                        [git_revision]:[library_or_mod_file]:[library_item].
                        All three are optional, defaults to taking the input
                        file from git's HEAD. If the given parameter does not
                        name an existing file or no git revision is given, the
                        file is taken from git's HEAD.
  path                  New version to compare. Format:
                        [library_or_mod_file]:[library_item], with the item
                        name optional.

options:
  -h, --help            show this help message and exit
  -n ONLY_NAMES, --only-names ONLY_NAMES
                        Only output symbols or footprints whose name matches
                        the given glob
  -u, --unchanged       Also output unchanged symbols or footprints
  -s SCREENSHOT_DIR, --screenshot-dir SCREENSHOT_DIR
                        Read (footprints) or write (symbols) screenshots
                        generated with kicad-cli to given directory instead of
                        re-generating them on the fly.
  -o OUTPUT, --output OUTPUT
                        Where to output the diff. Must be a directory for
                        symbol/footprint library comparisons, and must be a
                        file for individual symbol or footprint comparisons.
```


Tests
-----

To run the tests on your local machine, first create a Python virtualenv and
activate it:

```bash
virtualenv -p python3 .venv
. .venv/bin/activate
```

Next, install both `../common` and this directory as Python packages, plus the
requirements from this directory's `requirements.txt` and
`requirements-dev.txt`.
E.g., with this directory as your current working directory:

```bash
pip install -r ../common . -r requirements.txt -r requirements-dev.txt
```

**!!! NOTE** that you will have to repeat the above step after you've made any
changes to the Python and template files in this directory or in `../common`,
otherwise you'll be testing their previously-installed versions.
Naturally, this also goes for changes made *for you* by tools like Git, e.g.
after pulling changes.

Now you're ready to actually run the tests (note that your current working
directory **must** be the one this file is in, otherwise some tests will fail):

```bash
pytest
```

You can optionally run them with coverage enabled, which is currently a bit
unwieldy due to editable installs not working and many modules being installed
at the top-level (directly under `site-packages`):

```bash
pytest \
  --cov html_diff.html_diff \
  --cov print_fp_properties \
  --cov print_sym_properties \
  --cov render_fp \
  --cov render_sym \
  --cov svg_util \
  --cov-report term \
  --cov-report html \
  .
```

Open `htmlcov/index.html` in a browser to view the results.
