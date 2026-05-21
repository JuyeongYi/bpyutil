import importlib
import pkgutil

from bpyutil import commands as _commands_pkg
from bpyutil.subcommand import Subcommand


def discover() -> dict[str, type[Subcommand]]:
    """commands/ 하위 모듈을 모두 import한 뒤,
    Subcommand의 직접 서브클래스를 {name: cls}로 반환한다."""
    for _finder, mod_name, _ispkg in pkgutil.iter_modules(_commands_pkg.__path__):
        importlib.import_module(f"{_commands_pkg.__name__}.{mod_name}")

    result: dict[str, type[Subcommand]] = {}
    for cls in Subcommand.__subclasses__():
        if hasattr(cls, "name"):
            result[cls.name] = cls
    return result
