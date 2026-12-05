"""Check a branch's changed paths against a task's Owns section."""

import argparse
from fnmatch import fnmatchcase
from pathlib import Path
import re
import subprocess


def owned_paths(task_text):
    headings = re.split(r"^( {0,3}#{1,2}[ \t]+[^\n]+)$", task_text, flags=re.MULTILINE)
    for heading, body in zip(headings[1::2], headings[2::2]):
        if re.fullmatch(r" {0,3}##[ \t]+Owns(?:[ \t]+\([^\n]*\))?[ \t]*", heading):
            break
    else:
        raise ValueError("task file has no Owns section")

    paths = []
    note_depth = 0
    for token in re.findall(r"`[^`\n]+`|[()]", body):
        if token == "(":
            note_depth += 1
        elif token == ")":
            note_depth = max(0, note_depth - 1)
        elif note_depth == 0:
            paths.append(token[1:-1])
    return paths


def matches_path(parts, pattern):
    if not pattern:
        return not parts
    first, *rest = pattern
    if first == "**":
        if not rest:
            return bool(parts)
        return any(matches_path(parts[index:], rest) for index in range(len(parts) + 1))
    return bool(parts) and fnmatchcase(parts[0], first) and matches_path(parts[1:], rest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("branch")
    parser.add_argument("task_file", type=Path)
    parser.add_argument("--base", default="agent/integration")
    args = parser.parse_args()

    try:
        patterns = owned_paths(args.task_file.read_text(encoding="utf-8-sig"))
        task_id = re.match(r"[A-Za-z][A-Za-z0-9]*(?:-\d+)?(?=-|$)", args.task_file.stem)
        if task_id is None:
            raise ValueError("task filename must start with a task ID")
        patterns.append(f"docs/evidence/{task_id.group()}/**")
        patterns = [pattern.split("/") for pattern in patterns]

        # A rename can cross the ownership boundary, so check both paths.
        output = subprocess.check_output([
            "git", "diff", "--name-only", "--no-renames", "--no-relative",
            "--ignore-submodules=none", "-z", "--end-of-options",
            f"{args.base}...{args.branch}", "--",
        ])
    except (OSError, ValueError) as error:
        parser.error(str(error))
    except subprocess.CalledProcessError:
        return 2

    paths = output.decode("utf-8", errors="surrogateescape").split("\0")[:-1]
    violations = []
    for path in paths:
        parts = path.split("/")
        if not any(matches_path(parts, pattern) for pattern in patterns):
            violations.append(path)

    if violations:
        print(*violations, sep="\n")
        return 1
    print(f"scope OK ({len(paths)} files)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
