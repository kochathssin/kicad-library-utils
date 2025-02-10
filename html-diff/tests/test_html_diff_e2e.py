"""
"End-to-end" tests that test complete runs of html_diff.py.
"""

import shutil
import subprocess as sp
from pathlib import Path

import pytest
from html_diff.html_diff import main
from pytest import CaptureFixture


def test_no_args_fails_and_prints_help(capsys: CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main([])
    assert exc_info.value.code != 0
    output = capsys.readouterr()
    assert "error: the following arguments are required" in output.err


def test_print_help(capsys: CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exc_info:
        main(["-h"])
    assert exc_info.value.code == 0
    output = capsys.readouterr()
    assert "usage: " in output.out


def test_changed_fp_lib_to_git_head(tmp_path: Path) -> None:
    # Prepare Git repo
    sp.run(["git", "init"], cwd=tmp_path, check=True)
    sp.run(["git", "config", "user.name", "nobody"], cwd=tmp_path, check=True)
    sp.run(
        ["git", "config", "user.email", "nobody@example.net"],
        cwd=tmp_path,
        check=True,
    )
    fp_lib_path = tmp_path / "lib.pretty"
    fp_lib_path.mkdir()
    fp_path = fp_lib_path / "fp.kicad_mod"
    shutil.copy("tests/data/FabPolygon.kicad_mod", fp_path)
    sp.run(["git", "add", fp_lib_path], cwd=tmp_path)
    sp.run(["git", "commit", "-a", "-m", "msg"], cwd=tmp_path, check=True)
    # Change footprint
    fp_path.write_text(fp_path.read_text().replace("2 2", "2.123 2.123"))

    # Run
    main([str(fp_lib_path)])

    # Check that diff contains both unchanged and changed footprint data
    diff_html_path = tmp_path / "lib.diff" / "fp.html"
    diff_html = diff_html_path.read_text()
    assert "M 2.000000 2.000000 L -2.000000 2.000000" in diff_html
    assert "M 2.123000 2.123000 L -2.123000 2.123000" in diff_html


def test_changed_fp_lib_no_git(tmp_path: Path) -> None:
    # Prepare unchanged footprint library
    fp_lib_path = tmp_path / "lib.pretty"
    fp_lib_path.mkdir()
    fp_path = fp_lib_path / "fp.kicad_mod"
    shutil.copy("tests/data/FabPolygon.kicad_mod", fp_path)
    # Prepare changed footprint library
    changed_fp_lib_path = tmp_path / "changed" / "lib.pretty"
    changed_fp_lib_path.mkdir(parents=True)
    changed_fp_path = changed_fp_lib_path / "fp.kicad_mod"
    changed_fp_path.write_text(
        fp_path.read_text().replace("2 2", "2.123 2.123")
    )

    # Run
    main([str(fp_lib_path), str(changed_fp_lib_path)])

    # Check that diff contains both unchanged and changed footprint data
    diff_html_path = tmp_path / "changed" / "lib.diff" / "fp.html"
    diff_html = diff_html_path.read_text()
    assert "M 2.000000 2.000000 L -2.000000 2.000000" in diff_html
    assert "M 2.123000 2.123000 L -2.123000 2.123000" in diff_html
