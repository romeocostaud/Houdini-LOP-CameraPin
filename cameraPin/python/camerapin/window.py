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

import hou

try:
    from PySide6 import QtCore, QtGui, QtWidgets
except ImportError:
    from PySide2 import QtCore, QtGui, QtWidgets

from camerapin import core

NODE_ROLE = QtCore.Qt.UserRole + 1
PRIM_ROLE = QtCore.Qt.UserRole + 2

_window = None


def _icon(name):
    try:
        return hou.qt.Icon(name)
    except Exception:
        return QtGui.QIcon()


class CameraPinWindow(QtWidgets.QDialog):

    def __init__(self, parent=None):
        super(CameraPinWindow, self).__init__(parent)
        self.setWindowTitle("Camera Pin")
        self.setStyleSheet(hou.qt.styleSheet())
        self.setWindowFlag(QtCore.Qt.Tool, True)
        self._available = []
        self.missing = 0

        layout = QtWidgets.QVBoxLayout(self)
        layout.setSpacing(hou.ui.scaledSize(6))

        head = QtWidgets.QHBoxLayout()
        self.found_label = QtWidgets.QLabel("Available Camera(s)")
        head.addWidget(self.found_label, 1)
        rescan = QtWidgets.QToolButton()
        rescan.setIcon(_icon("BUTTONS_reload"))
        rescan.setAutoRaise(True)
        rescan.setToolTip("Look for cameras again")
        rescan.clicked.connect(self.rescan)
        head.addWidget(rescan)
        layout.addLayout(head)

        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText("Search")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._apply_filter)
        layout.addWidget(self.search)

        self.found = self._make_tree(remove_column=False)
        self.found.itemDoubleClicked.connect(lambda item, column: self.pin_selected())
        self.found.itemSelectionChanged.connect(self._update_buttons)
        layout.addWidget(self.found, 1)

        row = QtWidgets.QHBoxLayout()
        row.addStretch(1)
        self.pin_all_button = QtWidgets.QPushButton("Pin All")
        self.pin_all_button.setToolTip("Pin every camera listed above (the search filter applies)")
        self.pin_all_button.clicked.connect(self.pin_all)
        row.addWidget(self.pin_all_button)
        self.pin_button = QtWidgets.QPushButton("Always Show in Camera List")
        self.pin_button.setToolTip("Pin the selected cameras to the viewport camera menu")
        self.pin_button.clicked.connect(self.pin_selected)
        row.addWidget(self.pin_button)
        layout.addLayout(row)

        line = QtWidgets.QFrame()
        line.setFrameShape(QtWidgets.QFrame.HLine)
        line.setFrameShadow(QtWidgets.QFrame.Sunken)
        layout.addWidget(line)

        self.pinned_label = QtWidgets.QLabel()
        layout.addWidget(self.pinned_label)
        self.pinned = self._make_tree(remove_column=True)
        self.pinned.itemSelectionChanged.connect(self._update_buttons)
        layout.addWidget(self.pinned, 1)

        row = QtWidgets.QHBoxLayout()
        row.addStretch(1)
        self.clean_button = QtWidgets.QPushButton("Clean Up Missing")
        self.clean_button.setToolTip("Remove the cameras whose node or prim no longer exists")
        self.clean_button.clicked.connect(self.clean_missing)
        row.addWidget(self.clean_button)
        self.remove_button = QtWidgets.QPushButton("Remove Selected")
        self.remove_button.setToolTip("Unpin the selected cameras")
        self.remove_button.clicked.connect(self.remove_selected)
        row.addWidget(self.remove_button)
        layout.addLayout(row)

        self.resize(hou.ui.scaledSize(440), hou.ui.scaledSize(560))
        self.rescan()

    def _make_tree(self, remove_column):
        tree = QtWidgets.QTreeWidget()
        tree.setColumnCount(3 if remove_column else 2)
        tree.setHeaderLabels(["Camera", "Node", ""] if remove_column else ["Camera", "Node"])
        tree.setRootIsDecorated(False)
        tree.setUniformRowHeights(True)
        tree.setSelectionMode(QtWidgets.QAbstractItemView.ExtendedSelection)
        header = tree.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(0, QtWidgets.QHeaderView.Stretch)
        header.setSectionResizeMode(1, QtWidgets.QHeaderView.ResizeToContents)
        if remove_column:
            header.setSectionResizeMode(2, QtWidgets.QHeaderView.Fixed)
            tree.setColumnWidth(2, hou.ui.scaledSize(26))
        return tree

    def _item(self, node_path, prim_path, dim=False, missing=False):
        node = hou.node(node_path)
        item = QtWidgets.QTreeWidgetItem([prim_path, node.name() if node else node_path.rsplit("/", 1)[-1]])
        item.setIcon(0, _icon("LOP_camera"))
        item.setData(0, NODE_ROLE, node_path)
        item.setData(0, PRIM_ROLE, prim_path)
        item.setToolTip(0, "%s\n%s" % (prim_path, node_path))
        if dim:
            grey = QtGui.QBrush(QtGui.QColor(140, 140, 140))
            item.setForeground(0, grey)
            item.setForeground(1, grey)
        if missing:
            red = QtGui.QBrush(QtGui.QColor(220, 90, 80))
            item.setForeground(0, red)
            item.setForeground(1, red)
            item.setToolTip(0, "Missing: the node or the camera prim no longer exists (%s)." % node_path)
        return item

    def _add_remove_button(self, item):
        button = QtWidgets.QToolButton()
        button.setText("\u2715")
        button.setAutoRaise(True)
        button.setToolTip("Remove from the camera list (all selected rows if this one is selected)")
        button.clicked.connect(lambda checked=False, it=item: self._remove_row(it))
        self.pinned.setItemWidget(item, 2, button)

    @staticmethod
    def _entries(tree):
        return [(i.data(0, NODE_ROLE), i.data(0, PRIM_ROLE)) for i in tree.selectedItems()]

    def rescan(self):
        """List every camera of the scene (all Camera LOPs, plus the selected nodes)."""
        hou.ui.setStatusMessage("Camera Pin: looking for cameras...")
        self._available = core.available_cameras(core.selected_lop_nodes())
        hou.ui.setStatusMessage("")
        self._refill_found()
        self._refill_pinned()
        self._update_buttons()

    def _refill_found(self):
        already = set(core.pinned())
        self.found.clear()
        for node_path, prim_path in self._available:
            self.found.addTopLevelItem(self._item(node_path, prim_path, dim=(node_path, prim_path) in already))
        self._apply_filter()

    def _apply_filter(self, *args):
        words = self.search.text().lower().split()
        shown = 0
        for i in range(self.found.topLevelItemCount()):
            item = self.found.topLevelItem(i)
            text = ("%s %s" % (item.text(0), item.text(1))).lower()
            hide = not all(w in text for w in words)
            item.setHidden(hide)
            if hide:
                item.setSelected(False)
            else:
                shown += 1
        total = len(self._available)
        self.found_label.setText("Available Camera(s) (%s)" % (
            total if shown == total else "%d of %d" % (shown, total)))
        self._update_buttons()

    def _refill_pinned(self):
        self.pinned.clear()
        entries = core.pinned()
        for node_path, prim_path in entries:
            item = self._item(node_path, prim_path, missing=core.is_missing(node_path, prim_path))
            self.pinned.addTopLevelItem(item)
            self._add_remove_button(item)
        self.missing = sum(1 for e in entries if core.is_missing(*e))
        self.pinned_label.setText("Always in the camera list (%d)" % len(entries)
                                  + (", %d missing" % self.missing if self.missing else ""))

    def _visible_found(self):
        return [(self.found.topLevelItem(i).data(0, NODE_ROLE), self.found.topLevelItem(i).data(0, PRIM_ROLE))
                for i in range(self.found.topLevelItemCount()) if not self.found.topLevelItem(i).isHidden()]

    def _update_buttons(self):
        self.pin_button.setEnabled(bool(self.found.selectedItems()))
        self.pin_all_button.setEnabled(bool(self._visible_found()))
        self.clean_button.setEnabled(self.missing > 0)
        self.remove_button.setEnabled(bool(self.pinned.selectedItems()))

    def _refresh_after_change(self):
        self._refill_found()
        self._refill_pinned()
        self._update_buttons()

    def pin_selected(self):
        for node_path, prim_path in self._entries(self.found):
            core.pin(node_path, prim_path)
        self._refresh_after_change()

    def pin_all(self):
        core.pin_all(self._visible_found())
        self._refresh_after_change()

    def _remove_row(self, item):
        if item.isSelected():
            entries = self._entries(self.pinned)
        else:
            entries = [(item.data(0, NODE_ROLE), item.data(0, PRIM_ROLE))]
        # the button lives inside the row it removes: let its click finish first
        QtCore.QTimer.singleShot(0, lambda: self._remove(entries))

    def _remove(self, entries):
        for node_path, prim_path in entries:
            core.unpin(node_path, prim_path)
        self._refresh_after_change()

    def remove_selected(self):
        self._remove(self._entries(self.pinned))

    def clean_missing(self):
        core.clean_missing()
        self._refresh_after_change()

    def closeEvent(self, event):
        global _window
        _window = None
        super(CameraPinWindow, self).closeEvent(event)


def open_window():
    """Show the Camera Pin window (one at a time)."""
    global _window
    core.install_callback()
    if _window is not None:
        try:
            _window.rescan()
            _window.show()
            _window.raise_()
            _window.activateWindow()
            return _window
        except RuntimeError:
            _window = None
    _window = CameraPinWindow(hou.qt.mainWindow())
    _window.setAttribute(QtCore.Qt.WA_DeleteOnClose, True)
    _window.show()
    return _window
