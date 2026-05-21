import os

from bpyutil.errors import InputNotFoundError, UnsupportedFormatError

SUPPORTED_EXTENSIONS = (".fbx", ".obj")


def _ensure_bpy():
    import bpy
    return bpy


def load_mesh_file(path: str) -> None:
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFormatError(
            f"지원하지 않는 확장자: {ext}. {SUPPORTED_EXTENSIONS}만 지원."
        )
    if not os.path.exists(path):
        raise InputNotFoundError(path)

    bpy = _ensure_bpy()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if ext == ".fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_import(filepath=path)


def save_mesh_file(path: str) -> None:
    ext = os.path.splitext(path)[1].lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFormatError(
            f"지원하지 않는 확장자: {ext}. {SUPPORTED_EXTENSIONS}만 지원."
        )

    bpy = _ensure_bpy()
    if ext == ".fbx":
        bpy.ops.export_scene.fbx(filepath=path)
    elif ext == ".obj":
        bpy.ops.wm.obj_export(filepath=path)
