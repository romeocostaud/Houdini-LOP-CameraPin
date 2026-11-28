# DISCLAIMER: Claude ENTIRELY wrote this, and all the credit for the code goes
# to him. I'm not taking credit for it at all, I just had the idea, gave
# instructions, and mainly complained. Same story as Ghost
# (https://github.com/romeocostaud/Houdini-LOP-Ghost): a bothering gap in
# Solaris. Houdini supports pinning a camera natively
# (hou.SceneViewer.pinCamera("/stage/camera1:cam_main", True)), SideFX just
# never added a proper button for it in LOPs: only a menu entry for the camera
# you are already looking through, no list of the scene's cameras and nowhere
# to manage them. So this is my approach: a window with every camera of the
# scene and a search field, a button to pin the ones I pick, a cross to take
# them out again, plus a Pin All and a cleanup. Several times I said "no, not
# like that". Then it worked.
#
# Fork it, mod it, reuse it, I don't mind. Found a bug? Tell me, or better,
# break it on purpose and prove you're smarter than the AI.

"""Keep LOP cameras in the viewport camera list without wiring them in.

Houdini can pin a camera to the Scene Viewer (hou.SceneViewer.pinCamera). A
pinned camera shows up in the viewport camera menu whatever node you are
looking at. This module finds the cameras in LOP nodes, pins the ones you pick,
remembers them per scene file, and pins them again when a scene is loaded.
"""

import json
import os

import hou
from pxr import Usd, UsdGeom

STORE_NAME = "cameraPin.json"

_callback_installed = False


# ---------------------------------------------------------------- storage

def store_path():
    return os.path.join(hou.text.expandString("$HOUDINI_USER_PREF_DIR"), STORE_NAME)


def _read_all():
    try:
        with open(store_path(), "r") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_all(data):
    try:
        with open(store_path(), "w") as f:
            json.dump(data, f, indent=2, sort_keys=True)
    except Exception as e:
        hou.ui.setStatusMessage("Camera Pin: could not save the list (%s)" % e,
                                severity=hou.severityType.Warning)


def _scene_key():
    return hou.hipFile.path()


def pinned():
    """The pinned cameras of this scene file, as a list of (node path, prim path)."""
    return [tuple(e) for e in _read_all().get(_scene_key(), []) if len(e) == 2]


def _set_pinned(entries):
    data = _read_all()
    if entries:
        data[_scene_key()] = [list(e) for e in entries]
    else:
        data.pop(_scene_key(), None)
    _write_all(data)


def _camera_id(node_path, prim_path):
    return "%s:%s" % (node_path, prim_path)


# ---------------------------------------------------------------- pinning

def pin(node_path, prim_path):
    hou.SceneViewer.pinCamera(_camera_id(node_path, prim_path), True)
    entries = pinned()
    if (node_path, prim_path) not in entries:
        entries.append((node_path, prim_path))
        _set_pinned(entries)


def unpin(node_path, prim_path):
    try:
        hou.SceneViewer.pinCamera(_camera_id(node_path, prim_path), False)
    except Exception:
        pass
    _set_pinned([e for e in pinned() if e != (node_path, prim_path)])


def is_missing(node_path, prim_path):
    """True when the node is gone, or its stage no longer has the camera prim."""
    node = hou.node(node_path)
    if node is None:
        return True
    try:
        stage = node.stage()
        return stage is not None and not stage.GetPrimAtPath(prim_path).IsValid()
    except Exception:
        return False


def pin_all(entries):
    """Pin every (node path, prim path) of the list that is not pinned yet. Returns how many."""
    already = set(pinned())
    count = 0
    for node_path, prim_path in entries:
        if (node_path, prim_path) not in already:
            pin(node_path, prim_path)
            already.add((node_path, prim_path))
            count += 1
    return count


def pin_selected_nodes():
    """Pin every camera found in the selected LOP nodes. Returns (pinned now, found)."""
    cams = find_cameras(selected_lop_nodes())
    return pin_all(cams), len(cams)


def clean_missing():
    """Unpin the cameras whose node or prim no longer exists. Returns how many."""
    gone = [e for e in pinned() if is_missing(*e)]
    for node_path, prim_path in gone:
        unpin(node_path, prim_path)
    return len(gone)


def restore(*args):
    """Pin again every saved camera whose node still exists."""
    for node_path, prim_path in pinned():
        if hou.node(node_path) is None:
            continue
        try:
            hou.SceneViewer.pinCamera(_camera_id(node_path, prim_path), True)
        except Exception:
            pass


def install_callback():
    """Pin the saved cameras again whenever a scene is loaded or cleared."""
    global _callback_installed
    if _callback_installed:
        return

    def on_event(event_type):
        if event_type in (hou.hipFileEventType.AfterLoad, hou.hipFileEventType.AfterClear):
            restore()

    hou.hipFile.addEventCallback(on_event)
    _callback_installed = True


# ---------------------------------------------------------------- finding

def find_cameras(nodes):
    """Camera prims in the stage of each LOP node, as a list of (node path, prim path)."""
    found = []
    for node in nodes:
        try:
            stage = node.stage()
        except Exception:
            continue
        if stage is None:
            continue
        it = iter(Usd.PrimRange.Stage(stage))
        for prim in it:
            if prim.IsA(UsdGeom.Camera):
                found.append((node.path(), str(prim.GetPath())))
            elif prim.IsA(UsdGeom.Gprim) or prim.IsA(UsdGeom.PointInstancer):
                it.PruneChildren()
    return found


def all_camera_nodes():
    """Every Camera LOP in the scene."""
    try:
        return list(hou.nodeType(hou.lopNodeTypeCategory(), "camera").instances())
    except Exception:
        return []


def _lop_networks():
    roots = []
    stage_root = hou.node("/stage")
    if stage_root is not None:
        roots.append(stage_root)
    try:
        roots += list(hou.nodeType(hou.objNodeTypeCategory(), "lopnet").instances())
    except Exception:
        pass
    return roots


def end_nodes():
    """The last LOP node of every chain (nothing plugged below it). A camera that comes
    from a layer or a reference is in the stage of these nodes, so they reveal it."""
    found = []
    for root in _lop_networks():
        for node in root.children():
            if isinstance(node, hou.LopNode) and not node.outputs():
                found.append(node)
    return found


LAYER_NODE_TYPES = ("sublayer", "reference", "payload", "loadlayer")


def layer_nodes():
    """The LOP nodes that bring a USD layer or a reference into the stage: where cameras
    that live in files come from."""
    found = []
    for root in _lop_networks():
        for node in root.children():
            if isinstance(node, hou.LopNode) and node.type().name() in LAYER_NODE_TYPES:
                found.append(node)
    return found


def available_cameras(extra_nodes=()):
    """Every camera of the scene: the Camera LOPs first, then the selected nodes, then the
    nodes that load layers and references, then the end of each chain.
    A camera prim path is listed once, under the first node that has it."""
    nodes = sorted(all_camera_nodes(), key=lambda n: n.path())
    seen = {n.path() for n in nodes}
    for n in (list(extra_nodes) + sorted(layer_nodes(), key=lambda n: n.path())
              + sorted(end_nodes(), key=lambda n: n.path())):
        if n.path() not in seen:
            nodes.append(n)
            seen.add(n.path())
    cams, used = [], set()
    for node_path, prim_path in find_cameras(nodes):
        if prim_path not in used:
            used.add(prim_path)
            cams.append((node_path, prim_path))
    return cams


def selected_lop_nodes():
    return [n for n in hou.selectedNodes() if isinstance(n, hou.LopNode)]
