"""Run a program with ``install()`` already done, for one whose code is not yours:

    python -m youtube_transcript_api_suprsonic script.py ...
    python -m youtube_transcript_api_suprsonic -m package.module ...
    python -m youtube_transcript_api_suprsonic some-command ...      (a command an installed package brings)
"""

from __future__ import annotations

import os
import runpy
import sys
from importlib.metadata import entry_points

from . import install


def main() -> object:
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help") or args == ["-m"]:
        print(__doc__)
        return 0 if args and args[0] != "-m" else 2
    install()
    if args[0] == "-m":
        sys.argv = args[1:]
        sys.path.insert(0, os.getcwd())
        runpy.run_module(args[1], run_name="__main__", alter_sys=True)
        return 0
    sys.argv = args
    if os.path.isfile(args[0]):
        sys.path.insert(0, os.path.dirname(os.path.abspath(args[0])))
        runpy.run_path(args[0], run_name="__main__")
        return 0
    found = next(iter(entry_points(group="console_scripts", name=args[0])), None)
    if found is None:
        print(f"{args[0]} is neither a file here nor a command of a package installed in this Python.", file=sys.stderr)
        return 2
    return found.load()()


if __name__ == "__main__":
    sys.exit(main())  # type: ignore[arg-type]
