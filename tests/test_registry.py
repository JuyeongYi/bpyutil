from bpyutil.registry import discover
from bpyutil.subcommand import Subcommand


def test_discover_returns_dict_of_subcommands():
    result = discover()
    assert isinstance(result, dict)


def test_discover_keys_match_name_attribute():
    # 임시 서브커맨드 정의
    class _Tmp(Subcommand):
        """tmp."""

        name = "_tmp_for_test"

        @classmethod
        def register_cli(cls, subparsers):
            return subparsers.add_parser(cls.name)

        @classmethod
        def ui_widget_class(cls):
            return object

        def execute(self, args, ui_widget):
            return None

    result = discover()
    assert "_tmp_for_test" in result
    assert result["_tmp_for_test"] is _Tmp


def test_discover_imports_commands_package():
    import sys

    # discover()가 실제로 commands 패키지를 import하는지 확인하기 위해
    # 먼저 sys.modules에서 제거
    sys.modules.pop("bpyutil.commands", None)
    discover()
    assert "bpyutil.commands" in sys.modules


def test_discover_raises_on_duplicate_name():
    import pytest as _pytest

    class _A(Subcommand):
        """a."""

        name = "_dup_name_test"

        @classmethod
        def register_cli(cls, subparsers):
            return subparsers.add_parser(cls.name)

        @classmethod
        def ui_widget_class(cls):
            return object

        def execute(self, args, ui_widget):
            return None

    class _B(Subcommand):
        """b."""

        name = "_dup_name_test"

        @classmethod
        def register_cli(cls, subparsers):
            return subparsers.add_parser(cls.name)

        @classmethod
        def ui_widget_class(cls):
            return object

        def execute(self, args, ui_widget):
            return None

    with _pytest.raises(ValueError, match="duplicate subcommand name"):
        discover()
