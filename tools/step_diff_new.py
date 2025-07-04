#! /usr/bin/env python

import argparse
import logging
import os
import pathlib
import sys


def get_step_diff(old_path, new_path):
    import cadquery as cq

    old_path = pathlib.Path(old_path)
    new_path = pathlib.Path(new_path)

    if not old_path.is_file():
        print(f"Can't open file: {old_path}")
        return

    if not new_path.is_file():
        print(f"Can't open file: {new_path}")
        return

    old_model = cq.importers.importStep(str(old_path))
    new_model = cq.importers.importStep(str(new_path))
    assert(old_model)
    assert(new_model)

    model_added = new_model.cut(old_model)
    model_removed = old_model.cut(new_model)

    old_volume = old_model.val().Volume()
    new_volume = new_model.val().Volume()
    added_volume = model_added.val().Volume()
    removed_volume = model_removed.val().Volume()
    changed_volume = added_volume + removed_volume

    added_volume_proportion = added_volume / old_volume
    removed_volume_proportion = removed_volume / old_volume
    changed_volume_proportion = changed_volume / old_volume

    return {
        "model_added": model_added,
        "model_removed": model_removed,
        "old_volume": old_volume,
        "new_volume": new_volume,
        "added_volume": added_volume,
        "removed_volume": removed_volume,
        "changed_volume": changed_volume,
        "added_volume_proportion": added_volume_proportion,
        "removed_volume_proportion": removed_volume_proportion,
        "changed_volume_proportion": changed_volume_proportion,
    }


def save_step_diff(step_diff, out_path):
    out_path = pathlib.Path(out_path)

    if out_path.is_dir():
        print(f"Can't overwrite a directory: {out_path}")
        return

    try:
        out_path.touch()
    except FileNotFoundError:
        print(f"Parent directory doesn't exist: {out_path}")
        return
    except PermissionError:
        print(f"Permission denied when writing: {out_path}")
        return

    print(f"Saving STEP diff: {out_path}")

    import cadquery as cq

    assembly = cq.Assembly()
    assembly = assembly.add(step_diff["model_added"], name="added", color=cq.Color(0.0, 0.5, 0.0))
    assembly = assembly.add(step_diff["model_removed"], name="removed", color=cq.Color(0.5, 0.0, 0.0))

    assembly.save(str(out_path), "STEP")


def get_repo_diff(repo_dirpath, epsilon, diff_output):
    import git
    import tempfile

    exit_status = 0

    try:
        repo = git.Repo(repo_dirpath)
    except git.exc.InvalidGitRepositoryError:
        print("Path is not a git root directory")
        return 1

    temp_dir = tempfile.TemporaryDirectory(prefix="kicad-packages3D-")
    temp_dir_prefix = f"{temp_dir.name}{os.sep}"

    for repo_diff in repo.index.diff(None):
        step_blob = repo_diff.a_blob
        step_path = step_blob.path
        assert(repo_diff.change_type == "M")

        repo.index.checkout(step_path, prefix=temp_dir_prefix)
        
        old_step_path = f"{temp_dir_prefix}{step_path}"
        new_step_path = step_blob.abspath

        step_diff = get_step_diff(old_step_path, new_step_path)
        if not step_diff:
            exit_status = 1

        if step_diff["changed_volume_proportion"] > epsilon:
            print(f"{step_path}: CHANGED")
            if diff_output:
                diff_output_path = pathlib.Path(diff_output) / step_path
                diff_output_dirpath = diff_output_path.parent
                diff_output_dirpath.mkdir(parents=True, exist_ok=True)
                save_step_diff(step_diff, diff_output_path)
            exit_status = 1
        else:
            print(f"{step_path}: OK")

    return exit_status


def main():
    parser = argparse.ArgumentParser(description="check STEP files for changes")
    parser.add_argument("path", nargs="*", default=["."], help="local git repo or two files")
    parser.add_argument(
        "-e",
        "--epsilon",
        type=float,
        default=0.001,
        help="volume change epsilon (default 0.001)",
    )
    parser.add_argument(
        "--diff-output",
        help="diff output file or directory"
    )

    args = parser.parse_args()

    exit_status = 0

    if len(args.path) == 1:
        exit_status = get_repo_diff(args.path[0], args.epsilon, args.diff_output)
    elif len(args.path) == 2:
        step_diff = get_step_diff(args.path[0], args.path[1])
        if not step_diff:
            exit_status = 1
        elif step_diff["changed_volume_proportion"] > args.epsilon:
            print(f"3D shapes difference is {step_diff["changed_volume_proportion"] * 100:.2f}%")
            if args.diff_output:
                save_step_diff(step_diff, args.diff_output)
            exit_status = 1
        else:
            print(f"3D shapes are the same")
    else:
        print("Too many path arguments")
        exit_status = 1

    return exit_status


if __name__ == "__main__":
    sys.exit(main())
