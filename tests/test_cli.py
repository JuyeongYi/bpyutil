import pytest

from bpyutil import cli
from bpyutil.subcommand import Subcommand


class _Echo(Subcommand):
    """테스트용 에코 명령."""

    name = "_echo"
    calls: list[dict] = []

    @classmethod
    def register_cli(cls, subparsers):
        p = subparsers.add_parser(cls.name, description=cls.help_text())
        p.add_argument("--value", required=True)
        return p

    @classmethod
    def ui_widget_class(cls):
        return object

    def execute(self, args, ui_widget):
        type(self).calls.append({"args": args, "ui_widget": ui_widget})


@pytest.fixture(autouse=True)
def _reset_calls():
    _Echo.calls.clear()
    yield
    _Echo.calls.clear()


def test_build_parser_attaches_all_subcommands():
    parser = cli.build_parser({"_echo": _Echo})
    parsed = parser.parse_args(["_echo", "--value", "hi"])
    assert parsed.subcommand == "_echo"
    assert parsed.value == "hi"


def test_dispatch_runs_subcommand_execute_with_args_dict():
    exit_code = cli.dispatch(["_echo", "--value", "hi"], registry={"_echo": _Echo})
    assert exit_code == 0
    assert len(_Echo.calls) == 1
    call = _Echo.calls[0]
    assert call["args"]["value"] == "hi"
    assert call["ui_widget"] is None


def test_dispatch_returns_nonzero_on_bpyutil_error():
    from bpyutil.errors import InputNotFoundError

    class _Failing(Subcommand):
        """failing."""

        name = "_failing"

        @classmethod
        def register_cli(cls, subparsers):
            return subparsers.add_parser(cls.name, description=cls.help_text())

        @classmethod
        def ui_widget_class(cls):
            return object

        def execute(self, args, ui_widget):
            raise InputNotFoundError("missing.fbx")

    exit_code = cli.dispatch(["_failing"], registry={"_failing": _Failing})
    assert exit_code == 1


def test_dispatch_with_no_subcommand_returns_sentinel():
    exit_code = cli.dispatch([], registry={"_echo": _Echo})
    assert exit_code == cli.NO_SUBCOMMAND
