#! /usr/bin/env python

import argparse
import logging
import os
import pathlib
import sys

print("TODO: Fix making directories error when there is a file in the mkdir path")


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


def save_step_diff(step_diff, output_file_path):
    print(f"Saving diff: {output_file_path}")

    output_file_path = pathlib.Path(output_file_path)

    if output_file_path.is_dir():
        print(f"Can't overwrite a directory: {output_file_path}")
        return

    output_file_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        output_file_path.touch()
    except FileNotFoundError:
        print(f"Parent directory doesn't exist: {output_file_path}")
        return
    except PermissionError:
        print(f"Permission denied when writing: {output_file_path}")
        return

    import cadquery as cq
    assembly = cq.Assembly()
    assembly = assembly.add(step_diff["model_added"], name="added", color=cq.Color(0.0, 0.5, 0.0))
    assembly = assembly.add(step_diff["model_removed"], name="removed", color=cq.Color(0.5, 0.0, 0.0))
    assembly.save(str(output_file_path), "STEP")


def print_file(name):
    print(f"{name}: ", end="", flush=True)


def print_changed(step_diff):
    print(f"CHANGED ({step_diff["changed_volume_proportion"] * 100:.2f}%)")


def _get_repo_diff_change(repo, repo_diff, temp_dir_prefix, epsilon, diff_dir_path):
    step_blob = repo_diff.a_blob
    step_path = pathlib.Path(step_blob.path)

    if repo_diff.change_type == "D":
        print("MISSING")
        return 1

    assert(repo_diff.change_type == "M")

    repo.index.checkout(str(step_path), prefix=temp_dir_prefix)

    old_step_path = temp_dir_prefix / step_path
    new_step_path = step_blob.abspath
    step_diff = get_step_diff(old_step_path, new_step_path)
    if not step_diff:
        return 1

    if step_diff["changed_volume_proportion"] > epsilon:
        print_changed(step_diff)
        if diff_dir_path:
            save_step_diff(step_diff, diff_dir_path / step_path)
        return 1
    else:
        print("OK")
        return 0


def get_repo_changes(globs, repo_dir_path, epsilon, diff_dir_path):
    import git
    import tempfile

    errors_count = 0

    try:
        repo = git.Repo(repo_dir_path)
    except git.NoSuchPathError:
        print(f"Repo path doesn't exist: {repo_dir_path}")
        return 1
    except git.exc.InvalidGitRepositoryError:
        print(f"Repo path is not a git repositry: {repo_dir_path}")
        return 1

    temp_dir = tempfile.TemporaryDirectory(prefix="kicad-packages3D-")
    temp_dir_prefix = f"{temp_dir.name}{os.sep}"

    repo_diffs = repo.index.diff(None)
    repo_entries = list(map(lambda e: e[0], repo.index.entries))
    repo_path_entries = list(map(lambda e: pathlib.Path(e[0]), repo.index.entries))

    if globs:
        for glob in globs:
            step_paths = filter(lambda e: e.full_match(glob), repo_path_entries)
            step_paths = list(step_paths)

            if not step_paths:
                step_paths = [glob]

            for step_path in step_paths:
                step_path = str(step_path)
                print_file(step_path)

                if step_path not in repo_entries:
                    print("Not in repository")
                    errors_count += 1
                    continue

                repo_diff = list(filter(lambda d: d.a_blob.path == step_path, repo_diffs))
                if not repo_diff:
                    print("OK")
                    continue

                assert(len(repo_diff) == 1)
                repo_diff = repo_diff[0]

                status = _get_repo_diff_change(repo, repo_diff, temp_dir_prefix, epsilon, diff_dir_path)
                errors_count += status
    else:
        for repo_diff in repo_diffs:
            step_blob = repo_diff.a_blob
            step_path = step_blob.path
            print_file(step_path)

            status = _get_repo_diff_change(repo, repo_diff, temp_dir_prefix, epsilon, diff_dir_path)
            errors_count += status

    if errors_count:
        print(f"WARNING: {errors_count} changes or other errors")
        return 1
    else:
        return 0


def get_dir_pair_changes(old_dir, new_dir, epsilon, diff_dir_path):
    errors_count = 0

    for dir_path, dir_names, file_names in old_dir.walk():
        for file_name in file_names:
            old_file_path = dir_path / file_name
            if old_file_path.suffix != ".step":
                continue

            rel_path = old_file_path.relative_to(old_dir)
            new_file_path = new_dir / rel_path

            print_file(rel_path)

            if not new_file_path.exists():
                errors_count += 1
                print("MISSING")
                continue

            step_diff = get_step_diff(old_file_path, new_file_path)
            if not step_diff:
                errors_count += 1

            if step_diff["changed_volume_proportion"] > epsilon:
                errors_count += 1
                print_changed(step_diff)
                if diff_dir_path:
                    save_step_diff(step_diff, pathlib.Path(diff_dir_path) / rel_path)
            else:
                print("OK")

    if errors_count:
        print(f"WARNING: {errors_count} changes or other errors")
        return 1
    else:
        return 0


def get_file_pair_changes(old_file, new_file, epsilon, diff_file_path):
    print_file(new_file)

    step_diff = get_step_diff(old_file, new_file)
    if not step_diff:
        return 1

    if step_diff["changed_volume_proportion"] > epsilon:
        print_changed(step_diff)
        if diff_file_path:
            save_step_diff(step_diff, diff_file_path)
        return 1
    else:
        print("OK")
        return 0


def get_pair_changes(paths, epsilon, diff_dir_path):
    if len(paths) != 2:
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
        return get_dir_pair_changes(old_path, new_path, epsilon, diff_dir_path)
    else:
        return get_file_pair_changes(old_path, new_path, epsilon, diff_dir_path)


def main():
    parser = argparse.ArgumentParser(description="check STEP files for changes")
    parser.add_argument("path", nargs="*", help="footprint file or directory")
    parser.add_argument(
        "-R",
        "--repo",
        help="repository directory",
    )
    parser.add_argument(
        "-e",
        "--epsilon",
        type=float,
        default=0.001,
        help="volume change epsilon (default 0.001)",
    )
    parser.add_argument(
        "--diff",
        help="diff output path"
    )

    args = parser.parse_args()
    exit_status = 0

    if args.repo:
        exit_status = get_repo_changes(args.path, args.repo, args.epsilon, args.diff)
    else:
        exit_status = get_pair_changes(args.path, args.epsilon, args.diff)

    return exit_status


if __name__ == "__main__":
    sys.exit(main())
