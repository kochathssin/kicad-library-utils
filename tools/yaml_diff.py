#!/usr/bin/env python
import argparse

import dictdiffer
import yaml

parser = argparse.ArgumentParser(
    description="Compare semantic equality of two yaml files."
)
parser.add_argument("file_paths", type=str, nargs=2, help="paths to yamls")
args = parser.parse_args()

with open(args.file_paths[0], "r") as rdr:
    data1_dict = yaml.load(rdr.read(), Loader=yaml.FullLoader)

with open(args.file_paths[1], "r") as rdr:
    data2_dict = yaml.load(rdr.read(), Loader=yaml.FullLoader)

if data1_dict != data2_dict:
    additions = set()
    changes = set()
    deletions = set()
    for diff in dictdiffer.diff(data1_dict, data2_dict):
        if diff[0] == "add":
            if diff[1] == "":
                additions.add(diff[2][0][0])
            else:
                changes.add(diff[1])
        elif diff[0] == "remove":
            if diff[1] == "":
                deletions.add(diff[2][0][0])
            else:
                changes.add(diff[1])
        elif diff[0] == "change":
            keyname = diff[1].split(".")[0]
            changes.add(keyname)
    for i in additions:
        print(f"A {i}")
    for i in changes:
        print(f"M {i}")
    for i in deletions:
        print(f"D {i}")
    exit(1)
else:
    exit(0)
