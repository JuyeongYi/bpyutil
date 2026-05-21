import argparse

import pytest

from bpyutil.subcommand import Subcommand


class _Concrete(Subcommand):
    """이건 테스트용 더미 서브커맨드.

    여러 줄짜리 docstring이 들어 있다."""

    name = "_concrete"

    @classmethod
    def register_cli(cls, subparsers):
        return subparsers.add_parser(cls.name)

    @classmethod
    def ui_widget_class(cls):
        return object  # 테스트에선 진짜 위젯 쓰지 않음

    def execute(self, args, ui_widget):
        return None


def test_help_text_returns_stripped_docstring():
    text = _Concrete.help_text()
    assert text.startswith("이건 테스트용 더미 서브커맨드.")
    assert text == text.strip()


def test_help_text_empty_when_no_docstring():
    class _NoDoc(Subcommand):
        name = "_no_doc"

        @classmethod
        def register_cli(cls, subparsers):
            return subparsers.add_parser(cls.name)

        @classmethod
        def ui_widget_class(cls):
            return object

        def execute(self, args, ui_widget):
            return None

    assert _NoDoc.help_text() == ""


def test_cannot_instantiate_abstract_base():
    with pytest.raises(TypeError):
        Subcommand()


def test_concrete_subclass_can_be_instantiated_and_executed():
    instance = _Concrete()
    instance.execute({}, None)


def test_register_cli_attaches_subparser():
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="cmd")
    sub = _Concrete.register_cli(subparsers)
    assert sub is not None
    parsed = parser.parse_args(["_concrete"])
    assert parsed.cmd == "_concrete"
