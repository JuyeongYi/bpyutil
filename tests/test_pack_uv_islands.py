import pytest


@pytest.mark.bpy
def test_load_save_fbx_round_trip(cube_fbx, tmp_path):
    bpy = pytest.importorskip("bpy")
    from bpyutil.commands.pack_uv_islands import load_mesh_file, save_mesh_file

    load_mesh_file(cube_fbx)
    meshes_before = [o for o in bpy.data.objects if o.type == "MESH"]
    assert len(meshes_before) >= 1

    out = tmp_path / "out.fbx"
    save_mesh_file(str(out))
    assert out.exists()


@pytest.mark.bpy
def test_load_save_obj_round_trip(cube_obj, tmp_path):
    bpy = pytest.importorskip("bpy")
    from bpyutil.commands.pack_uv_islands import load_mesh_file, save_mesh_file

    load_mesh_file(cube_obj)
    assert any(o.type == "MESH" for o in bpy.data.objects)

    out = tmp_path / "out.obj"
    save_mesh_file(str(out))
    assert out.exists()


def test_load_unsupported_extension_raises():
    from bpyutil.commands.pack_uv_islands import load_mesh_file
    from bpyutil.errors import UnsupportedFormatError

    with pytest.raises(UnsupportedFormatError):
        load_mesh_file("foo.blend")


def test_load_missing_file_raises():
    from bpyutil.commands.pack_uv_islands import load_mesh_file
    from bpyutil.errors import InputNotFoundError

    with pytest.raises(InputNotFoundError):
        load_mesh_file("does_not_exist.fbx")
