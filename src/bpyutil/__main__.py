import sys

from bpyutil import cli
from bpyutil.registry import discover


def main() -> int:
    argv = sys.argv[1:]
    registry = discover()

    if not argv:
        from bpyutil.gui import run_gui

        return run_gui(registry)

    return cli.dispatch(argv, registry)


if __name__ == "__main__":
    sys.exit(main())
