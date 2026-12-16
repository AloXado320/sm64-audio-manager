from Qt import QtCore, QtGui, QtWidgets, QtCompat


def _enum(owner, group, member):
    """Return an enum member whether the binding scopes enums (Qt 6) or not (Qt 5)."""
    scoped = getattr(owner, group, None)
    if scoped is not None and hasattr(scoped, member):
        return getattr(scoped, member)
    return getattr(owner, member)


def qt_exec(widget):
    """Call ``exec()`` on a QApplication/QDialog for both Qt 5 and Qt 6 bindings."""
    exec_method = getattr(widget, "exec", None)
    if exec_method is not None:
        return exec_method()
    return widget.exec_()


# QtCore.Qt
ALIGN_LEFT = _enum(QtCore.Qt, "AlignmentFlag", "AlignLeft")
ALIGN_RIGHT = _enum(QtCore.Qt, "AlignmentFlag", "AlignRight")
ALIGN_HCENTER = _enum(QtCore.Qt, "AlignmentFlag", "AlignHCenter")
ALIGN_CENTER = _enum(QtCore.Qt, "AlignmentFlag", "AlignCenter")
ALIGN_BOTTOM = _enum(QtCore.Qt, "AlignmentFlag", "AlignBottom")

ITEM_IS_EDITABLE = _enum(QtCore.Qt, "ItemFlag", "ItemIsEditable")

ORIENTATION_HORIZONTAL = _enum(QtCore.Qt, "Orientation", "Horizontal")
ORIENTATION_VERTICAL = _enum(QtCore.Qt, "Orientation", "Vertical")

WAIT_CURSOR = _enum(QtCore.Qt, "CursorShape", "WaitCursor")

# QPalette.ColorRole
PALETTE_WINDOW = _enum(QtGui.QPalette, "ColorRole", "Window")
PALETTE_WINDOW_TEXT = _enum(QtGui.QPalette, "ColorRole", "WindowText")
PALETTE_BUTTON = _enum(QtGui.QPalette, "ColorRole", "Button")
PALETTE_BASE = _enum(QtGui.QPalette, "ColorRole", "Base")
PALETTE_DARK = _enum(QtGui.QPalette, "ColorRole", "Dark")

# QFrame.Shape
FRAME_STYLED_PANEL = _enum(QtWidgets.QFrame, "Shape", "StyledPanel")
FRAME_HLINE = _enum(QtWidgets.QFrame, "Shape", "HLine")
FRAME_NO_FRAME = _enum(QtWidgets.QFrame, "Shape", "NoFrame")

# QSizePolicy.Policy
SIZE_POLICY_FIXED = _enum(QtWidgets.QSizePolicy, "Policy", "Fixed")
SIZE_POLICY_EXPANDING = _enum(QtWidgets.QSizePolicy, "Policy", "Expanding")
SIZE_POLICY_MINIMUM = _enum(QtWidgets.QSizePolicy, "Policy", "Minimum")

# QFileDialog enums
FILE_MODE_DIRECTORY = _enum(QtWidgets.QFileDialog, "FileMode", "Directory")
FILE_MODE_EXISTING_FILE = _enum(QtWidgets.QFileDialog, "FileMode", "ExistingFile")
FILE_MODE_ANY_FILE = _enum(QtWidgets.QFileDialog, "FileMode", "AnyFile")
FILE_VIEW_DETAIL = _enum(QtWidgets.QFileDialog, "ViewMode", "Detail")
FILE_ACCEPT_SAVE = _enum(QtWidgets.QFileDialog, "AcceptMode", "AcceptSave")
DIALOG_ACCEPTED = _enum(QtWidgets.QFileDialog, "DialogCode", "Accepted")
