import pytest

from bpyutil.errors import BpyutilError, InputNotFoundError, UnsupportedFormatError


def test_input_not_found_inherits_from_bpyutil_error():
    assert issubclass(InputNotFoundError, BpyutilError)


def test_unsupported_format_inherits_from_bpyutil_error():
    assert issubclass(UnsupportedFormatError, BpyutilError)


def test_bpyutil_error_inherits_from_exception():
    assert issubclass(BpyutilError, Exception)


def test_can_raise_and_catch_specific_as_base():
    with pytest.raises(BpyutilError):
        raise InputNotFoundError("missing.fbx")
