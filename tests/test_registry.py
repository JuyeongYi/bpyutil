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
    discover()
    assert "bpyutil.commands" in sys.modules
