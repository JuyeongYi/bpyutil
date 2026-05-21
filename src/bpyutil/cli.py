import argparse
import sys
from collections.abc import Sequence

from bpyutil.errors import BpyutilError
from bpyutil.subcommand import Subcommand

NO_SUBCOMMAND = 2


def build_parser(registry: dict[str, type[Subcommand]]) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="bpyutil",
        description="Blender bpy 기반 메시/렌더링 자동화 유틸리티",
    )
    subparsers = parser.add_subparsers(
        dest="subcommand",
        title="subcommands",
        metavar="<subcommand>",
    )
    for cls in registry.values():
        cls.register_cli(subparsers)
    return parser


def dispatch(
    argv: Sequence[str],
    registry: dict[str, type[Subcommand]],
) -> int:
    parser = build_parser(registry)
    parsed = parser.parse_args(list(argv))
    if not parsed.subcommand:
        return NO_SUBCOMMAND

    cls = registry[parsed.subcommand]
    args_dict = vars(parsed)
    args_dict.pop("subcommand", None)

    try:
        cls().execute(args_dict, None)
    except BpyutilError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0
