# NOTE that this was written only to have an installable package that lets the
# pytest tests of html-diff work at all, but in its current state is **NOT**
# meant to be used to install it for general usage.
# In particular:
# - It installs all Python files *directly* under `site-packages`.
# - The package name "common" is obviously overly generic.
# Combined, this means that you only ever want to install this in
# easily-discarded virtualenvs.
from setuptools import setup

setup(
    name="common",
    version="0.1.0",
    py_modules=[
        "boundingbox",
        "geometry",
        "kicad_mod",
        "kicad_sym",
        "lib_table",
        "print_color",
        "rulebase",
        "setup",
        "sexpr",
    ],
)
