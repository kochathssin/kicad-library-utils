# NOTE that this was written only to have an installable package that lets the
# pytest tests work at all, but in its current state is **NOT** meant to be
# used to install it for general usage.
# In particular:
# - You still need to install `requirements.txt` and `requirements-dev.txt`
#   separately.
# - It installs all files under `src` *twice* times (directly under
#   `site-packges` and under the `html_diff` package), which makes a mess,
#   so you only want to do this in easily-discarded virtualenvs.
from setuptools import setup

setup(
    name="html-diff",
    version="0.1.0",
    package_dir={
        "": "src",
        "html_diff": "src",
        "html_diff.templates": "templates",
    },
    packages=["html_diff", "html_diff.templates"],
    py_modules=[
        "print_fp_properties",
        "print_sym_properties",
        "render_fp",
        "render_sym",
        "svg_util",
    ],
    include_package_data=True,
)
