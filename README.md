# Camera Pin

Keep LOP cameras in the Solaris viewport camera list, without wiring them in.

> **DISCLAIMER:** Claude ENTIRELY wrote this, and all the credit for the code goes to him. I'm not taking credit for it at all, I just had the idea, gave instructions, and mainly complained. Same story as [Ghost](https://github.com/romeocostaud/Houdini-LOP-Ghost): a bothering gap in Solaris. Houdini supports pinning a camera natively (`hou.SceneViewer.pinCamera("/stage/camera1:cam_main", True)`), SideFX just never added a proper button for it in LOPs: only a menu entry for the camera you are already looking through, no list of the scene's cameras and nowhere to manage them. So this is my approach: a window with every camera of the scene and a search field, a button to pin the ones I pick, a cross to take them out again, plus a Pin All and a cleanup. Several times I said "no, not like that". Then it worked.
>
> Fork it, mod it, reuse it, I don't mind. Found a bug? Tell me, or better, break it on purpose and prove you're smarter than the AI.

The viewport camera menu only shows the cameras of the node you are viewing.
To look through a camera from somewhere else, you wire it in or merge it, look,
then unplug it. Houdini can pin a camera so it stays in that menu whatever node
you view (**Pin Current Camera** in the menu, or `hou.SceneViewer.pinCamera`).
Camera Pin builds on that and adds what was missing for a big scene: every
camera of the scene listed and searchable, a few pinned in one click, and
everything that is pinned managed from one place.

<video src="https://github.com/romeocostaud/Houdini-LOP-CameraPin/raw/main/docs/cameraPinDemo.mp4" controls muted loop width="100%"></video>

*A 20 s walkthrough. [Open the video full size](docs/cameraPinDemo.mp4).*

[![Camera Pin demo preview](docs/cameraPinDemo.gif)](docs/cameraPinDemo.mp4)

| Find and select | Pinned list | In the viewport camera menu |
|---|---|---|
| ![search](docs/cameraPinSearch.png) | ![pinned](docs/cameraPinPinned.png) | ![menu](docs/cameraPinMenu.png) |

Nothing is added to your network. No node is created or connected. Pinning only
changes the viewport camera menu, and the list is saved next to your Houdini
preferences, never in the .hip.

## Install

1. Download this repository (Code > Download ZIP) and unzip it.
2. Copy the `cameraPin` folder and `cameraPin.json` into your Houdini packages
   folder, for example `Documents/houdini22.0/packages/`
3. Restart Houdini.
4. Add the shelf once: click the `+` at the right of the shelf tabs, then
   **Shelves > Camera Pin**.

To uninstall, delete `cameraPin` and `cameraPin.json`.

## Use

Click **Pin Cameras** on the shelf to open the window.

### Available Camera(s)

The top list shows every camera of the scene: all the Camera LOPs, the cameras
that come from USD layers and references (Sublayer, Reference, Payload and Load
Layer nodes), and any camera found in the LOP nodes you have selected.

Type in the search field to filter by camera or node name. Pick one or several
cameras (double-click takes one) and click **Always Show in Camera List**, or
click **Pin All** to pin everything listed, the search filter included.
Cameras that are already pinned are greyed out.

### Always in the camera list

The bottom list holds everything that is pinned. They now appear in the
viewport camera menu as `USD: /path/to/camera`, whatever node you are viewing.

The cross at the end of a row removes that camera, or all the selected rows when
the row is part of the selection. **Remove Selected** does the same from the
button. Rows shown in red are cameras whose node or camera prim no longer
exists: **Clean Up Missing** removes them all.


### Other controls

- **Pin Selected Cameras** (shelf): pins every camera of the selected nodes
  straight away, without opening the window.
- **Refresh** (top right of the window): look for cameras again after changing
  the scene or the selection.

## Good to know

- The pinned list is saved per scene file in `cameraPin.json` in your Houdini
  preferences folder, and pinned again when you open the scene.
- Cameras are found by reading the output of each Camera LOP, of each layer or
  reference node, of the last node of each chain and of each selected node. A
  very heavy node takes as long to cook as it normally does. A camera created
  by another kind of node in the middle of a graph, and removed further down, is
  not listed: select that node and refresh.
- The startup file that pins your cameras again lives in
  `cameraPin/python3.13libs`, the Python folder of Houdini 22. For another
  Houdini version, rename it to match (for example `python3.11libs`).

Tested on Houdini 22.0.400 only.
