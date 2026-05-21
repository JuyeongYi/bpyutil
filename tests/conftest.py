import pytest


@pytest.fixture(scope="session")
def cube_fbx(tmp_path_factory):
    """프로그래밍적으로 cube + UV unwrap된 .fbx 픽스처를 만든다."""
    bpy = pytest.importorskip("bpy")
    out = tmp_path_factory.mktemp("fixtures") / "cube.fbx"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project()
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.export_scene.fbx(filepath=str(out))
    return str(out)


@pytest.fixture(scope="session")
def cube_obj(tmp_path_factory):
    bpy = pytest.importorskip("bpy")
    out = tmp_path_factory.mktemp("fixtures") / "cube.obj"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add()
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project()
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.wm.obj_export(filepath=str(out))
    return str(out)
