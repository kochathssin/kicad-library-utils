#! /usr/bin/env python

# Note: cadquery is not imported here, because importing it is slow
# and this could be done just before the lines which make use of it.
#
# Note: git is not imported here, because it's an external library,
# and this script could be used without it, if the Git functionality
# is not used.

import argparse
import os
import pathlib
import re
import sys
import tempfile


def load_step_file(path):
    import cadquery as cq

    try:
        model = cq.importers.importStep(str(path))
        return model
    except ValueError:
        print(f"Can't load STEP file: {path}")
        return None


def get_step_diff(old_path, new_path):
    old_path = pathlib.Path(old_path)
    new_path = pathlib.Path(new_path)

    if not old_path.is_file():
        print(f"Can't access file: {old_path}")
        return

    if not new_path.is_file():
        print(f"Can't access file: {new_path}")
        return

    old_model = load_step_file(old_path)
    new_model = load_step_file(new_path)

    if not old_model or not new_model:
        return

    old_volume = old_model.val().Volume()
    new_volume = new_model.val().Volume()

    if old_volume == 0 or new_volume == 0:
        model_added = new_model
        model_removed = old_model
    else:
        model_added = new_model.cut(old_model)
        model_removed = old_model.cut(new_model)

    added_volume = model_added.val().Volume()
    removed_volume = model_removed.val().Volume()
    changed_volume = added_volume + removed_volume

    if old_volume == 0 and new_volume == 0:
        added_volume_proportion = 0.0
        removed_volume_proportion = 0.0
        changed_volume_proportion = 0.0
    elif old_volume == 0:
        added_volume_proportion = float("inf")
        removed_volume_proportion = 0.0
        changed_volume_proportion = float("inf")
    else:
        added_volume_proportion = added_volume / old_volume
        removed_volume_proportion = removed_volume / old_volume
        changed_volume_proportion = changed_volume / old_volume

    return {
        "model_name": old_path.stem,
        "old_model": old_model,
        "new_model": new_model,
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


def save_step_diff(step_diff, output_file_path, colors):
    print(f"Saving diff: {output_file_path}")

    output_file_path = pathlib.Path(output_file_path)

    if output_file_path.is_dir():
        print(f"Can't overwrite directory: {output_file_path}")
        return

    try:
        output_file_path.parent.mkdir(parents=True, exist_ok=True)
    except PermissionError:
        print(f"Make directory permission denied: {output_file_path.parent}")
        return
    except (FileExistsError, NotADirectoryError):
        print(f"Can't make directory: {output_file_path.parent}")
        return

    try:
        output_file_path.touch()
    except PermissionError:
        print(f"Write permission denied: {output_file_path}")
        return

    import cadquery as cq

    unchanged_color = cq.Color(*colors["unchanged"])
    added_color = cq.Color(*colors["added"])
    removed_color = cq.Color(*colors["removed"])

    if step_diff["old_model"].val().Volume() == 0:
        unchanged = step_diff["old_model"]
    else:
        unchanged = step_diff["old_model"].intersect(step_diff["new_model"])

    assembly = cq.Assembly(name=step_diff["model_name"])
    assembly = assembly.add(
        unchanged,
        name="unchanged",
        color=unchanged_color,
    )
    assembly = assembly.add(
        step_diff["model_added"],
        name="added",
        color=added_color,
    )
    assembly = assembly.add(
        step_diff["model_removed"],
        name="removed",
        color=removed_color,
    )
    assembly.export(str(output_file_path), "STEP")


def _print_file(name):
    print(f"{name}: ", end="", flush=True)


def _print_changed(step_diff):
    print(f"CHANGED ({step_diff['changed_volume_proportion'] * 100:.2f}%)")


def _get_repo_diff_change(
    repo, repo_diff, temp_dir_prefix, epsilon, diff_out_path, colors
):
    step_blob = repo_diff.a_blob
    step_path = pathlib.Path(step_blob.path)

    assert repo_diff.change_type == "M"

    repo.index.checkout(str(step_path), prefix=temp_dir_prefix)

    old_step_path = temp_dir_prefix / step_path
    new_step_path = step_blob.abspath
    step_diff = get_step_diff(old_step_path, new_step_path)
    if not step_diff:
        return 1

    if step_diff["changed_volume_proportion"] > epsilon:
        _print_changed(step_diff)
        if diff_out_path:
            save_step_diff(step_diff, diff_out_path / step_path, colors)
        return 1
    else:
        print("OK")
        return 0


def get_repo_changes(
    globs, repo_dir_path, epsilon, diff_out_path, ignore_missing, colors
):
    import git

    errors_count = 0

    try:
        repo = git.Repo(repo_dir_path)
    except git.NoSuchPathError:
        print(f"Repo path doesn't exist: {repo_dir_path}")
        return 1
    except git.exc.InvalidGitRepositoryError:
        print(f"Repo path is not a git repository: {repo_dir_path}")
        return 1

    temp_dir = tempfile.TemporaryDirectory(prefix="kicad-packages3D-")
    temp_dir_prefix = f"{temp_dir.name}{os.sep}"

    repo_diffs = repo.index.diff(None)

    for repo_diff in repo_diffs:
        step_path = pathlib.Path(repo_diff.a_blob.path)

        if step_path.suffix.lower() != ".step":
            continue

        if globs:
            match = False

            for glob in globs:
                if step_path.full_match(glob):
                    match = True
                    break

            if not match:
                continue

        if repo_diff.change_type == "D":
            if not ignore_missing:
                errors_count += 1
                _print_file(step_path)
                print("MISSING")
            continue

        _print_file(step_path)

        status = _get_repo_diff_change(
            repo, repo_diff, temp_dir_prefix, epsilon, diff_out_path, colors
        )
        errors_count += status

    if errors_count:
        print(
            f"WARNING: {errors_count} {'error' if errors_count == 1 else 'errors'} found"
        )
        return 1
    else:
        return 0


def get_dir_pair_changes(
    old_dir, new_dir, epsilon, diff_out_path, ignore_missing, colors
):
    errors_count = 0
    old_file_paths = []

    for dir_path, dir_names, file_names in old_dir.walk():
        for file_name in file_names:
            old_file_path = dir_path / file_name
            if old_file_path.suffix.lower() == ".step":
                old_file_paths.append(old_file_path)

    for old_file_path in sorted(old_file_paths):
        rel_path = old_file_path.relative_to(old_dir)
        new_file_path = new_dir / rel_path

        if not new_file_path.exists():
            if not ignore_missing:
                errors_count += 1
                _print_file(rel_path)
                print("MISSING")
            continue

        _print_file(rel_path)

        step_diff = get_step_diff(old_file_path, new_file_path)
        if not step_diff:
            errors_count += 1

        if step_diff["changed_volume_proportion"] > epsilon:
            errors_count += 1
            _print_changed(step_diff)
            if diff_out_path:
                save_step_diff(
                    step_diff, pathlib.Path(diff_out_path) / rel_path, colors
                )
        else:
            print("OK")

    if errors_count:
        print(
            f"WARNING: {errors_count} {'error' if errors_count == 1 else 'errors'} found"
        )
        return 1
    else:
        return 0


def get_file_pair_changes(old_file, new_file, epsilon, diff_file_path, colors):
    _print_file(new_file)

    step_diff = get_step_diff(old_file, new_file)
    if not step_diff:
        return 1

    if step_diff["changed_volume_proportion"] > epsilon:
        _print_changed(step_diff)
        if diff_file_path:
            save_step_diff(step_diff, diff_file_path, colors)
        return 1
    else:
        print("OK")
        return 0


def get_pair_changes(paths, epsilon, diff_out_path, ignore_missing, colors):
    if len(paths) < 2:
        print("Provide two paths")
        return 1

    if len(paths) > 2:
        print("Provide only two paths")
        return 1

    old_path = pathlib.Path(paths[0])
    new_path = pathlib.Path(paths[1])

    if not old_path.exists():
        print(f"Path doesn't exist: {old_path}")
        return 1

    if not new_path.exists():
        print(f"Path doesn't exist: {new_path}")
        return 1

    if old_path.is_dir() != new_path.is_dir():
        print("Provide two file or two directories")
        return 1

    if old_path.is_dir():
        return get_dir_pair_changes(
            old_path, new_path, epsilon, diff_out_path, ignore_missing, colors
        )
    else:
        return get_file_pair_changes(old_path, new_path, epsilon, diff_out_path, colors)


def color(arg):
    arg_re = re.compile(r"^([^,]*),([^,]*),([^,]*)(,[^,]*)?$")
    arg_match = arg_re.match(arg)
    assert arg_match
    arg = arg.split(",")
    if len(arg) == 3:
        arg.append("1.0")
    arg = tuple(map(float, arg))

    return arg


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Check STEP files for changes. You can provide two files, "
            "two directories, or a Git repository with the -R argument. "
            "When using the -R argument, glob patterns could be "
            "provided to check only any matching STEP files. "
            "The glob paths are relative to the repository path."
        )
    )
    parser.add_argument(
        "path", nargs="*", help="STEP file, directory, or glob (with -R)."
    )
    parser.add_argument(
        "-R",
        "--repo",
        help="Repository directory.",
    )
    parser.add_argument(
        "--ignore-missing",
        action=argparse.BooleanOptionalAction,
        help="Ignore missing files when comparing two directories or a repo.",
    )
    parser.add_argument(
        "-e",
        "--epsilon",
        type=float,
        default="0.001",
        help="Volume change epsilon (default 0.1%%).",
    )
    parser.add_argument("-o", "--diff-output", help="Diff output directory or file.")

    # Note: The colors here are have different values for each main
    # color channel on purpose. If one color is "0.0, 0.0, 0.5", and
    # another is "0.0, 0.5, 0.0", then KiCad draws those two color as
    # if they are the same!
    parser.add_argument(
        "--diff-unchanged-color",
        type=color,
        default=color("0.0, 0.0, 0.50001, 1.0"),
        help="Diff unchanged color (default '0.0, 0.0, 0.5, 1.0').",
    )
    parser.add_argument(
        "--diff-added-color",
        type=color,
        default=color("0.0, 0.50002, 0.0, 1.0"),
        help="Diff added color (default '0.0, 0.5, 0.0, 1.0').",
    )
    parser.add_argument(
        "--diff-removed-color",
        type=color,
        default=color("0.50003, 0.0, 0.0, 1.0"),
        help="Diff removed color (default '0.5, 0.0, 0.0, 1.0').",
    )

    args = parser.parse_args()

    colors = {
        "unchanged": args.diff_unchanged_color,
        "added": args.diff_added_color,
        "removed": args.diff_removed_color,
    }

    exit_status = 0

    if args.repo:
        exit_status = get_repo_changes(
            args.path,
            args.repo,
            args.epsilon,
            args.diff_output,
            args.ignore_missing,
            colors,
        )
    else:
        exit_status = get_pair_changes(
            args.path, args.epsilon, args.diff_output, args.ignore_missing, colors
        )

    return exit_status


if __name__ == "__main__":
    sys.exit(main())
