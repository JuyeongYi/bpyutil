import importlib
import pkgutil

from bpyutil import commands as _commands_pkg
from bpyutil.subcommand import Subcommand


def discover() -> dict[str, type[Subcommand]]:
    """commands/ 하위 모듈을 모두 import한 뒤,
    Subcommand의 직접 서브클래스를 {name: cls}로 반환한다.

    같은 `name`을 가진 두 서브커맨드가 있으면 ValueError를 발생시킨다.
    """
    importlib.import_module(_commands_pkg.__name__)
    for _finder, mod_name, _ispkg in pkgutil.iter_modules(_commands_pkg.__path__):
        importlib.import_module(f"{_commands_pkg.__name__}.{mod_name}")

    result: dict[str, type[Subcommand]] = {}
    for cls in Subcommand.__subclasses__():
        if not hasattr(cls, "name"):
            continue
        if cls.name in result:
            raise ValueError(
                f"duplicate subcommand name: {cls.name!r} "
                f"(defined in {result[cls.name].__module__} and {cls.__module__})"
            )
        result[cls.name] = cls
    return result
