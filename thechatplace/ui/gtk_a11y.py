"""Name controls for Orca, which wx can't do on Linux, and make announcements
through Orca from the app's own window.

Measured with wxPython 4.2.3 / wxWidgets 3.2.7 (Debian 13) and Orca 48:
``SetName()`` reaches nothing native and ``SetAccessible()`` raises
``NotImplementedError`` (``wx.Accessible`` is Windows-only). wxGTK does link
a label to the control after it (``labelled-by``), but to the control's outer
widget. A ``wx.ListBox`` is a ``GtkScrolledWindow`` around a ``GtkTreeView``,
and a multi-line ``wx.TextCtrl`` one around a ``GtkTextView``; Orca lands on
the inner one, which had no name, so the session list was read as "table
with 0 rows 1 column". A control drawn by wx itself (the status bar's text
parts) was read as "panel".

So, as ``mac_a11y`` does for VoiceOver, the name goes on the native widget,
here through ATK (GTK 3's accessibility layer, which at-spi2 hands to Orca),
with ctypes rather than PyGObject, which isn't a dependency. The widget is
``GetGtkWidget()``, not ``GetHandle()``: on GTK that's an X window id, and
0 until the window is shown.

``announce`` sends text to Orca as an ATK notification (Orca 45.2 and later
present it). Orca only presents those from the active window, so the main
window uses it (for orca.py) only while The Chat Place is active.

A list row's accessible name doesn't help (#11): Orca 48 reads a row's
displayed text. It reads the row's description after it, so the messages
list's rows get the rest of the message there (``set_row_description``).
See dev-notes/linux-port.md.

This module doesn't import wx, so its logic can be tested anywhere, and
everything in it is a no-op off Linux or without GTK 3.
"""
from __future__ import annotations

import ctypes
import re
import sys

IS_LINUX = sys.platform.startswith("linux")

_libs = None  # (gtk, atk, gobject, glib), or False once loading has failed


class _GList(ctypes.Structure):
    """GLib's doubly linked list, as GTK hands back children and labels."""


_GList._fields_ = [("data", ctypes.c_void_p), ("next", ctypes.POINTER(_GList)),
                   ("prev", ctypes.POINTER(_GList))]


def _load():
    """GTK 3, ATK, GObject and GLib, or None. Loaded by soname, so a built
    app gets the copies wx already loaded."""
    global _libs
    if _libs is None:
        _libs = False
        if IS_LINUX:
            try:
                gtk = ctypes.CDLL("libgtk-3.so.0")
                atk = ctypes.CDLL("libatk-1.0.so.0")
                gobject = ctypes.CDLL("libgobject-2.0.so.0")
                glib = ctypes.CDLL("libglib-2.0.so.0")
            except OSError:
                return None
            vp, cp, i, b = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_bool
            gtk.gtk_widget_get_accessible.restype = vp
            gtk.gtk_widget_get_accessible.argtypes = [vp]
            gtk.gtk_scrolled_window_get_type.restype = ctypes.c_size_t
            gtk.gtk_bin_get_child.restype = vp
            gtk.gtk_bin_get_child.argtypes = [vp]
            gtk.gtk_container_get_type.restype = ctypes.c_size_t
            gtk.gtk_container_get_children.restype = vp
            gtk.gtk_container_get_children.argtypes = [vp]
            gtk.gtk_widget_grab_focus.argtypes = [vp]
            gtk.gtk_get_current_event.restype = vp
            gtk.gtk_get_current_event.argtypes = []
            gtk.gtk_menu_bar_get_type.restype = ctypes.c_size_t
            gobject.g_signal_connect_data.restype = ctypes.c_ulong
            gobject.g_signal_connect_data.argtypes = [vp, cp, vp, vp, vp, i]
            gtk.gtk_key_snooper_install.restype = ctypes.c_uint
            gtk.gtk_key_snooper_install.argtypes = [vp, vp]
            gtk.gtk_widget_get_toplevel.restype = vp
            gtk.gtk_widget_get_toplevel.argtypes = [vp]
            gtk.gtk_widget_list_mnemonic_labels.restype = vp
            gtk.gtk_widget_list_mnemonic_labels.argtypes = [vp]
            gtk.gtk_label_get_type.restype = ctypes.c_size_t
            gtk.gtk_widget_get_can_focus.restype = b
            gtk.gtk_widget_get_can_focus.argtypes = [vp]
            gtk.gtk_widget_set_can_focus.argtypes = [vp, b]
            gtk.gtk_label_get_mnemonic_widget.restype = vp
            gtk.gtk_label_get_mnemonic_widget.argtypes = [vp]
            gtk.gtk_label_set_mnemonic_widget.argtypes = [vp, vp]
            gtk.gtk_label_get_text.restype = cp
            gtk.gtk_label_get_text.argtypes = [vp]
            gtk.gtk_frame_get_type.restype = ctypes.c_size_t
            gtk.gtk_frame_get_label_widget.restype = vp
            gtk.gtk_frame_get_label_widget.argtypes = [vp]
            gtk.gtk_combo_box_get_type.restype = ctypes.c_size_t
            gtk.gtk_toggle_button_get_type.restype = ctypes.c_size_t
            gtk.gtk_container_forall.argtypes = [vp, vp, vp]
            gtk.gtk_widget_get_mapped.restype = b
            gtk.gtk_widget_get_mapped.argtypes = [vp]
            gobject.g_object_get_data.restype = vp
            gobject.g_object_get_data.argtypes = [vp, cp]
            gobject.g_object_set_data.argtypes = [vp, cp, vp]
            glib.g_list_free.argtypes = [vp]
            gobject.g_type_check_instance_is_a.restype = b
            gobject.g_type_check_instance_is_a.argtypes = [vp, ctypes.c_size_t]
            gobject.g_signal_lookup.restype = ctypes.c_uint
            gobject.g_signal_lookup.argtypes = [cp, ctypes.c_size_t]
            atk.atk_object_set_name.argtypes = [vp, cp]
            atk.atk_object_set_description.argtypes = [vp, cp]
            atk.atk_object_get_description.restype = cp
            atk.atk_object_get_description.argtypes = [vp]
            atk.atk_object_get_name.restype = cp
            atk.atk_object_get_name.argtypes = [vp]
            atk.atk_object_set_role.argtypes = [vp, i]
            atk.atk_object_get_role.restype = i
            atk.atk_object_get_role.argtypes = [vp]
            atk.atk_role_for_name.restype = i
            atk.atk_role_for_name.argtypes = [cp]
            atk.atk_object_get_type.restype = ctypes.c_size_t
            atk.atk_table_ref_at.restype = vp
            atk.atk_table_ref_at.argtypes = [vp, i, i]
            atk.atk_table_get_type.restype = ctypes.c_size_t
            gobject.g_object_unref.argtypes = [vp]
            # Variadic: its arguments are given types at each call.
            gobject.g_signal_emit_by_name.restype = None
            _libs = (gtk, atk, gobject, glib)
    return _libs or None


def _list_items(glist) -> list:
    """The pointers in a GList GTK handed over, which is then freed (its
    items belong to GTK)."""
    items = []
    node = ctypes.cast(glist, ctypes.POINTER(_GList))
    while node:
        items.append(node.contents.data)
        node = node.contents.next
    if glist:
        _load()[3].g_list_free(glist)
    return items


def _widget(window):
    """`window`'s GtkWidget pointer, or None."""
    try:
        pointer = window.GetGtkWidget()
    except (AttributeError, RuntimeError, NotImplementedError):
        return None
    try:
        value = int(pointer)
    except (TypeError, ValueError):
        return None
    return ctypes.c_void_p(value) if value else None


def _target(window):
    """The widget Orca lands on: the one inside a scrolled window (a list's
    tree view, a multi-line text box's text view), else the widget itself."""
    libs = _load()
    widget = _widget(window) if libs else None
    if widget is None:
        return None
    gtk, _atk, gobject, _glib = libs
    if gobject.g_type_check_instance_is_a(widget, gtk.gtk_scrolled_window_get_type()):
        inner = gtk.gtk_bin_get_child(widget)
        if inner:
            return ctypes.c_void_p(inner)
    return widget


def _accessible(window, inner: bool = True):
    libs = _load()
    widget = _target(window) if inner else (_widget(window) if libs else None)
    if widget is None:
        return None
    accessible = libs[0].gtk_widget_get_accessible(widget)
    return ctypes.c_void_p(accessible) if accessible else None


def set_label(window, label: str) -> bool:
    """Give `window` the name Orca reads. True if it was applied. False,
    never an exception, off Linux or without a native widget."""
    if not IS_LINUX or not label:
        return False
    try:
        accessible = _accessible(window)
        if accessible is None:
            return False
        atk = _load()[1]
        if (atk.atk_object_get_name(accessible) or b"").decode("utf-8", "replace") != label:
            atk.atk_object_set_name(accessible, label.encode("utf-8"))
        _name_combo_buttons(_target(window), label)
        return True
    except Exception:  # noqa: BLE001 - never break the window over a name
        return False


# -- A choice box's inner button (#454) ------------------------------------------------------
#
# A wx.Choice is a GtkComboBox, and focus on it goes to the GtkToggleButton
# GTK keeps inside it, which has no name of its own. Orca 46 finds the combo
# box above the button and reads that, with its name, but not every time: on
# 2 of 5 CI runs it read just "toggle button not pressed". So the button gets
# the combo box's name too. It's one of GTK's internal children, which
# gtk_container_get_children leaves out, so it's found with
# gtk_container_forall. A GTK that makes the button late (older GTK 3 made it
# when the style was applied) or makes a new one has it named when the combo
# box is next shown ("map"), from the combo box's own name then.

_FORALL = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)
_MAP_HANDLER = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)
#: Data set on a combo box whose "map" is already watched.
_WATCHED = b"tcp-454-button-named-on-map"


def _inside(widget, limit: int = 4) -> list:
    """Every widget inside ``widget``, GTK's internal ones included, to
    ``limit`` levels down."""
    gtk, _atk, gobject, _glib = _load()
    if limit <= 0 or not gobject.g_type_check_instance_is_a(widget, gtk.gtk_container_get_type()):
        return []
    children = []
    callback = _FORALL(lambda child, _data: children.append(child))
    gtk.gtk_container_forall(widget, ctypes.cast(callback, ctypes.c_void_p), None)
    found = []
    for child in children:
        child = ctypes.c_void_p(child)
        found.append(child)
        found += _inside(child, limit - 1)
    return found


def _is_combo(widget) -> bool:
    gtk, _atk, gobject, _glib = _load()
    return widget is not None and bool(
        gobject.g_type_check_instance_is_a(widget, gtk.gtk_combo_box_get_type()))


def _combo_buttons(widget) -> list:
    """The toggle buttons inside ``widget`` if it's a GtkComboBox, else []."""
    if not _is_combo(widget):
        return []
    gtk, _atk, gobject, _glib = _load()
    kind = gtk.gtk_toggle_button_get_type()
    return [w for w in _inside(widget) if gobject.g_type_check_instance_is_a(w, kind)]


def _widget_name(widget) -> str:
    gtk, atk, _gobject, _glib = _load()
    accessible = gtk.gtk_widget_get_accessible(widget)
    name = atk.atk_object_get_name(ctypes.c_void_p(accessible)) if accessible else None
    return (name or b"").decode("utf-8", "replace")


def _set_widget_name(widget, label: str) -> None:
    gtk, atk, _gobject, _glib = _load()
    accessible = gtk.gtk_widget_get_accessible(widget)
    if accessible and _widget_name(widget) != label:
        atk.atk_object_set_name(ctypes.c_void_p(accessible), label.encode("utf-8"))


def _on_combo_map(widget, _data):
    try:
        widget = ctypes.c_void_p(widget)
        name = _widget_name(widget)
        if name:
            for button in _combo_buttons(widget):
                _set_widget_name(button, name)
    except Exception:  # noqa: BLE001 - never break showing a window over a name
        pass


#: One handler for every combo box, alive for the app's life as GTK holds it.
_COMBO_MAP = _MAP_HANDLER(_on_combo_map)


def _name_combo_buttons(widget, label: str) -> None:
    """Name the toggle buttons inside ``widget``, if it's a combo box, now
    and each time it's shown."""
    if not _is_combo(widget):
        return
    for button in _combo_buttons(widget):
        _set_widget_name(button, label)
    gobject = _load()[2]
    if not gobject.g_object_get_data(widget, _WATCHED):
        gobject.g_signal_connect_data(widget, b"map", ctypes.cast(_COMBO_MAP, ctypes.c_void_p),
                                      None, None, 0)
        gobject.g_object_set_data(widget, _WATCHED, ctypes.c_void_p(1))


def combo_buttons(window) -> list[dict]:
    """Each toggle button inside a combo box shown in ``window`` (a top-level
    window), as ``{"combo": the combo box's name, "name": the button's}``,
    the names Orca gets. For the visual probe's Orca audit (tools/orca_names.py,
    #454): AT-SPI's tree doesn't lead to the button, only focus does. []
    off Linux."""
    if not IS_LINUX:
        return []
    try:
        libs = _load()
        top = _widget(window) if libs else None
        if top is None:
            return []
        mapped = libs[0].gtk_widget_get_mapped
        return [{"combo": _widget_name(widget), "name": _widget_name(button)}
                for widget in [top] + _inside(top, limit=40)
                if _is_combo(widget) and mapped(widget)
                for button in _combo_buttons(widget)]
    except Exception:  # noqa: BLE001
        return []


def set_description(window, text: str) -> bool:
    """Give `window` a description Orca reads after its name and role. True
    if it was applied. False, never an exception, off Linux or without a
    native widget."""
    if not IS_LINUX:
        return False
    try:
        accessible = _accessible(window)
        if accessible is None:
            return False
        # Empty text clears it: a description that's no longer true, such as
        # the session list's filter once cleared (#548), must go.
        _load()[1].atk_object_set_description(accessible, (text or "").encode("utf-8"))
        return True
    except Exception:  # noqa: BLE001 - never break the window over a description
        return False


def get_description(window) -> str | None:
    """The description Orca would read for `window`, or None. For tests."""
    if not IS_LINUX:
        return None
    try:
        accessible = _accessible(window)
        if accessible is None:
            return None
        text = _load()[1].atk_object_get_description(accessible)
        return text.decode("utf-8", "replace") if text is not None else None
    except Exception:  # noqa: BLE001
        return None


def get_label(window) -> str | None:
    """The name Orca would read for `window`, or None. For tests."""
    if not IS_LINUX:
        return None
    try:
        accessible = _accessible(window)
        if accessible is None:
            return None
        name = _load()[1].atk_object_get_name(accessible)
        return name.decode("utf-8", "replace") if name is not None else None
    except Exception:  # noqa: BLE001
        return None


def set_role(window, role: str) -> bool:
    """Give `window` an ATK role by ATK's name for it ("label",
    "statusbar"). For controls wx draws itself, which GTK calls "panel"."""
    if not IS_LINUX:
        return False
    try:
        accessible = _accessible(window, inner=False)
        if accessible is None:
            return False
        atk = _load()[1]
        value = atk.atk_role_for_name(role.encode("ascii"))
        if value <= 0:
            return False
        atk.atk_object_set_role(accessible, value)
        return True
    except Exception:  # noqa: BLE001
        return False


def get_role(window) -> int | None:
    """The ATK role number, for tests."""
    if not IS_LINUX:
        return None
    try:
        accessible = _accessible(window, inner=False)
        return None if accessible is None else _load()[1].atk_object_get_role(accessible)
    except Exception:  # noqa: BLE001
        return None


def role_number(role: str) -> int | None:
    libs = _load()
    return libs[1].atk_role_for_name(role.encode("ascii")) if libs else None


def _gtk_label(window):
    """`window`'s GtkLabel (a wx.StaticText's widget is one), or None."""
    libs = _load()
    widget = _widget(window) if libs else None
    if widget is None:
        return None
    gtk, _atk, gobject, _glib = libs
    if gobject.g_type_check_instance_is_a(widget, gtk.gtk_label_get_type()):
        return widget
    return None


def focus_inside(window) -> bool:
    """A list takes focus on the tree view inside its scrolled window, the
    widget Orca reads, never on the scrolled window itself (#786). GTK 3 lets
    a scrolled window take focus, and wxGTK points the access key of the
    label before a control at the control's outer widget whenever that can
    take focus. (A multi-line text box's scrolled window wxGTK already makes
    unfocusable, so this changes nothing for one.) It does so again at
    idle, each time the tab order changes (a control enabled, added or
    removed: wxWindowGTK::RealizeTabOrder), so pointing it elsewhere once
    doesn't last. With the outer widget unable to take focus, wxGTK itself
    picks the inner one every time. Tab is unchanged: GTK passes focus from
    the scrolled window to its child. True if it applied. False, never an
    exception, off Linux or for any other widget."""
    if not IS_LINUX:
        return False
    try:
        libs = _load()
        outer = _widget(window) if libs else None
        if outer is None:
            return False
        gtk, _atk, gobject, _glib = libs
        if not gobject.g_type_check_instance_is_a(outer, gtk.gtk_scrolled_window_get_type()):
            return False
        inner = gtk.gtk_bin_get_child(outer)
        if not inner or not gtk.gtk_widget_get_can_focus(ctypes.c_void_p(inner)):
            return False
        gtk.gtk_widget_set_can_focus(outer, False)
        return True
    except Exception:  # noqa: BLE001 - never break the window over an access key
        return False


def label_target_is_inner(label, control) -> bool | None:
    """Whether `label`'s access key goes to `control`'s inner widget (the one
    Orca reads), or None off Linux or without native widgets. For tests."""
    if not IS_LINUX:
        return None
    try:
        gtk_label = _gtk_label(label)
        target = _target(control)
        if gtk_label is None or target is None:
            return None
        pointed = _load()[0].gtk_label_get_mnemonic_widget(gtk_label)
        return bool(pointed) and pointed == target.value
    except Exception:  # noqa: BLE001
        return None


def _own_label(window):
    """The GtkLabel that is `window`'s own label: a static text's widget, or
    the frame label of a radio box or group box (each a GtkFrame). Or None."""
    libs = _load()
    widget = _widget(window) if libs else None
    if widget is None:
        return None
    gtk, _atk, gobject, _glib = libs
    if gobject.g_type_check_instance_is_a(widget, gtk.gtk_frame_get_type()):
        inner = gtk.gtk_frame_get_label_widget(widget)
        widget = ctypes.c_void_p(inner) if inner else None
    if widget is not None and gobject.g_type_check_instance_is_a(
            widget, gtk.gtk_label_get_type()):
        return widget
    return None


# void (*)(GObject *, GParamSpec *, gpointer): a "notify::" handler.
_NOTIFY_HANDLER = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)


def _drop_mnemonic_widget(label, _pspec, _data):
    # Setting it to none notifies again, which finds none and stops.
    try:
        gtk = _load()[0]
        if gtk.gtk_label_get_mnemonic_widget(label):
            gtk.gtk_label_set_mnemonic_widget(label, None)
    except Exception:  # noqa: BLE001 - never break the window over a label
        pass


# One handler for every label, kept for the app's life: GTK holds it.
_DROP_MNEMONIC_WIDGET = _NOTIFY_HANDLER(_drop_mnemonic_widget)


def unlink_own_label(window) -> bool:
    """Keep `window`'s own label (a radio box's or group box's, or a static
    text) from labelling another control, now and for as long as it exists.
    wxGTK makes such a label the label of the next control that takes focus
    (wxWindowGTK::RealizeTabOrder), which is right for a static text but not
    for a radio box: Settings' first check box was read as "Announcements,
    Announce when any listed session finishes a turn". wxGTK does it again at
    idle each time a control is enabled, added or removed, so undoing it once
    didn't last: choosing a speech engine with a rate enables Speaking Rate,
    and the check box had "Announcements" back (#793). So the label's
    mnemonic widget is cleared each time it's set ("notify::mnemonic-widget").
    The label's own access key, if any, then does nothing on Linux. True if
    it applied. False, never an exception, off Linux or without a label."""
    if not IS_LINUX:
        return False
    try:
        label = _own_label(window)
        if label is None:
            return False
        gtk, _atk, gobject, _glib = _load()
        gobject.g_signal_connect_data(
            label, b"notify::mnemonic-widget",
            ctypes.cast(_DROP_MNEMONIC_WIDGET, ctypes.c_void_p), None, None, 0)
        _drop_mnemonic_widget(label.value, None, None)
        return True
    except Exception:  # noqa: BLE001
        return False


def labelled_by(window) -> list | None:
    """The text of each label whose access key goes to `window`'s inner
    widget (the one Orca reads; GTK's labelled-by), or None off Linux or
    without a native widget. For tests."""
    if not IS_LINUX:
        return None
    try:
        target = _target(window)
        if target is None:
            return None
        gtk, _atk, gobject, _glib = _load()
        texts = []
        for label in _list_items(gtk.gtk_widget_list_mnemonic_labels(target)):
            label = ctypes.c_void_p(label)
            text = (gtk.gtk_label_get_text(label)
                    if gobject.g_type_check_instance_is_a(label, gtk.gtk_label_get_type())
                    else None)
            texts.append((text or b"").decode("utf-8", "replace"))
        return texts
    except Exception:  # noqa: BLE001
        return None


#: ATK's AtkLive values, the "notification" signal's politeness.
_LIVE_POLITE, _LIVE_ASSERTIVE = 1, 2


def announce(window, text: str, interrupt: bool = True) -> bool:
    """Send `text` to Orca as an announcement from `window` (Orca 45.2 and
    later present it, in speech and braille). True if it was sent.

    ATK 2.50's "notification" signal, which carries a politeness: assertive
    for an announcement, which cuts off what Orca is saying, polite for a
    confirmation, which waits. Older ATK has only "announcement". Orca
    presents these only from the active window, so the caller checks that.
    Call on the UI thread."""
    if not IS_LINUX or not text:
        return False
    try:
        accessible = _accessible(window, inner=False)
        if accessible is None:
            return False
        _gtk, atk, gobject, _glib = _load()
        data = text.encode("utf-8")
        if gobject.g_signal_lookup(b"notification", atk.atk_object_get_type()):
            live = _LIVE_ASSERTIVE if interrupt else _LIVE_POLITE
            gobject.g_signal_emit_by_name(accessible, b"notification", ctypes.c_char_p(data),
                                          ctypes.c_int(live))
            return True
        if gobject.g_signal_lookup(b"announcement", atk.atk_object_get_type()):
            gobject.g_signal_emit_by_name(accessible, b"announcement", ctypes.c_char_p(data))
            return True
        return False
    except Exception:  # noqa: BLE001
        return False


def set_row_description(listbox, row: int, text: str) -> bool:
    """What Orca reads after row `row`'s own text (#11). Orca reads a list
    row's displayed text, not its accessible name, but it does read the
    description after it, so a row that shows less than it should say gets
    the rest here. "" removes it."""
    if not IS_LINUX or row < 0:
        return False
    try:
        accessible = _accessible(listbox)
        if accessible is None:
            return False
        _gtk, atk, gobject, _glib = _load()
        if not gobject.g_type_check_instance_is_a(accessible, atk.atk_table_get_type()):
            return False
        cell = atk.atk_table_ref_at(accessible, row, 0)
        if not cell:
            return False
        cell = ctypes.c_void_p(cell)
        try:
            if (atk.atk_object_get_description(cell) or b"").decode("utf-8", "replace") != text:
                atk.atk_object_set_description(cell, text.encode("utf-8"))
        finally:
            gobject.g_object_unref(cell)
        return True
    except Exception:  # noqa: BLE001
        return False


def report_focused_row(listbox, row: int) -> bool:
    """Tell Orca the focus is on row `row` of `listbox` (#836), as GTK does
    when the list's cursor moves: ATK's "active-descendant-changed" on the
    list, with the row's cell. For rows replaced under a list that keeps the
    focus (Express's rows in place of a chat's messages, and back), GTK's own
    report names a cell that has gone by the time Orca asks about it, and
    Orca 46 then says nothing about the row. Orca takes a report of the row
    it's already on as no change, so nothing is read twice. True if sent."""
    if not IS_LINUX or row < 0:
        return False
    try:
        accessible = _accessible(listbox)
        if accessible is None:
            return False
        _gtk, atk, gobject, _glib = _load()
        if not gobject.g_type_check_instance_is_a(accessible, atk.atk_table_get_type()):
            return False
        cell = atk.atk_table_ref_at(accessible, row, 0)
        if not cell:
            return False
        cell = ctypes.c_void_p(cell)
        try:
            gobject.g_signal_emit_by_name(accessible, b"active-descendant-changed", cell)
        finally:
            gobject.g_object_unref(cell)
        return True
    except Exception:  # noqa: BLE001
        return False


def get_row_description(listbox, row: int) -> str | None:
    """Row `row`'s description, for tests."""
    if not IS_LINUX:
        return None
    try:
        accessible = _accessible(listbox)
        if accessible is None:
            return None
        _gtk, atk, gobject, _glib = _load()
        cell = atk.atk_table_ref_at(accessible, row, 0)
        if not cell:
            return None
        cell = ctypes.c_void_p(cell)
        try:
            text = atk.atk_object_get_description(cell)
        finally:
            gobject.g_object_unref(cell)
        return text.decode("utf-8", "replace") if text is not None else None
    except Exception:  # noqa: BLE001
        return None


#: GTK_TREE_VIEW_COLUMN_AUTOSIZE: the column as wide as its widest row.
_COLUMN_AUTOSIZE = 1


def _declare_tree_calls(gtk, atk, gobject) -> None:
    """The tree view, cell layout and ATK state calls the checked list's
    functions below make. Declared once, on first use."""
    vp, i, b = ctypes.c_void_p, ctypes.c_int, ctypes.c_bool
    gtk.gtk_tree_view_get_column.restype = vp
    gtk.gtk_tree_view_get_column.argtypes = [vp, i]
    gtk.gtk_tree_view_get_n_columns.restype = ctypes.c_uint
    gtk.gtk_tree_view_get_n_columns.argtypes = [vp]
    gtk.gtk_tree_view_remove_column.argtypes = [vp, vp]
    gtk.gtk_cell_layout_get_cells.restype = vp
    gtk.gtk_cell_layout_get_cells.argtypes = [vp]
    gtk.gtk_cell_layout_pack_start.argtypes = [vp, vp, b]
    gtk.gtk_cell_layout_clear.argtypes = [vp]
    gtk.gtk_cell_layout_get_area.restype = vp
    gtk.gtk_cell_layout_get_area.argtypes = [vp]
    gtk.gtk_cell_area_set_focus_cell.argtypes = [vp, vp]
    gtk.gtk_cell_layout_add_attribute.argtypes = [vp, vp, ctypes.c_char_p, i]
    gtk.gtk_tree_view_column_set_sizing.argtypes = [vp, i]
    gtk.gtk_tree_view_column_set_expand.argtypes = [vp, b]
    gtk.gtk_tree_path_new_from_string.restype = vp
    gtk.gtk_tree_path_new_from_string.argtypes = [ctypes.c_char_p]
    gtk.gtk_tree_path_free.argtypes = [vp]
    gtk.gtk_tree_view_set_cursor.argtypes = [vp, vp, vp, b]
    gtk.gtk_tree_view_get_cursor.argtypes = [vp, ctypes.POINTER(vp), ctypes.POINTER(vp)]
    gtk.gtk_tree_path_get_indices.restype = ctypes.POINTER(i)
    gtk.gtk_tree_path_get_indices.argtypes = [vp]
    gtk.gtk_tree_view_get_type.restype = ctypes.c_size_t
    gobject.g_object_ref.restype = vp
    gobject.g_object_ref.argtypes = [vp]
    atk.atk_object_get_n_accessible_children.restype = i
    atk.atk_object_get_n_accessible_children.argtypes = [vp]


_tree_calls_declared = False


def _tree_view(listbox):
    """`listbox`'s GtkTreeView and the libraries, or (None, None)."""
    global _tree_calls_declared
    libs = _load()
    view = _target(listbox) if libs else None
    if view is None:
        return None, None
    gtk, atk, gobject, _glib = libs
    if not _tree_calls_declared:
        _declare_tree_calls(gtk, atk, gobject)
        _tree_calls_declared = True
    if not gobject.g_type_check_instance_is_a(view, gtk.gtk_tree_view_get_type()):
        return None, None
    return view, libs


def check_box_and_name_in_one_column(checklist) -> bool:
    """Put the check box and the item's name of each row of a
    ``wx.CheckListBox`` in one column, as GTK's own checked lists have them
    (#873). wxGTK makes two columns, a check box column and a name column,
    and Orca reads only the cell it's on unless the row it's on has changed:
    Orca 46 compares row numbers even across lists, so Tab from row 1 of one
    list to row 1 of the next read "check box checked" and no name, and Orca
    50 never reads the whole row on Tab. A cell with a check box and a name
    in it Orca reads as both ("Claude. check box checked.") every time.
    GTK then reports a tick on the check box inside the cell, which Orca
    doesn't read, since Orca is on the cell; the list's owner says the new
    state (``filter_dialog``). Call it straight after making the list,
    before ATK is asked about any row: a row's accessible made before keeps
    the two-column shape. True if done. The model is unchanged, so wx's
    calls (Check, IsChecked, the item text) work as before."""
    if not IS_LINUX:
        return False
    try:
        view, libs = _tree_view(checklist)
        if view is None:
            return False
        gtk, _atk, gobject, _glib = libs
        if gtk.gtk_tree_view_get_n_columns(view) != 2:
            return False
        box_column = gtk.gtk_tree_view_get_column(view, 0)
        name_column = gtk.gtk_tree_view_get_column(view, 1)
        boxes = _list_items(gtk.gtk_cell_layout_get_cells(box_column))
        names = _list_items(gtk.gtk_cell_layout_get_cells(name_column))
        if len(boxes) != 1 or len(names) != 1:
            return False
        # Kept while they're taken out of their columns. The check box's
        # "toggled" handler, wx's, is on the renderer, so it stays.
        box, name = gobject.g_object_ref(boxes[0]), gobject.g_object_ref(names[0])
        gtk.gtk_tree_view_remove_column(view, name_column)
        gtk.gtk_cell_layout_clear(box_column)
        # The check box only as wide as itself, and the name in the rest:
        # packed as wxGTK packed it, the two shared the spare width, and the
        # names moved away from their boxes.
        gtk.gtk_cell_layout_pack_start(box_column, box, False)
        gtk.gtk_cell_layout_pack_start(box_column, name, True)
        # wxGTK keeps the check in model column 0, and the item in column 1
        # when there are check boxes.
        gtk.gtk_cell_layout_add_attribute(box_column, box, b"active", 0)
        gtk.gtk_cell_layout_add_attribute(box_column, name, b"text", 1)
        # The check box has the focus within the row. With none, as clearing
        # left it, GTK spent the first Down or Up in a list on giving it the
        # focus, and the row stayed where it was.
        area = gtk.gtk_cell_layout_get_area(box_column)
        if area:
            gtk.gtk_cell_area_set_focus_cell(ctypes.c_void_p(area), box)
        gobject.g_object_unref(ctypes.c_void_p(box))
        gobject.g_object_unref(ctypes.c_void_p(name))
        # wxGTK made the check box column a fixed 22 pixels wide.
        gtk.gtk_tree_view_column_set_sizing(box_column, _COLUMN_AUTOSIZE)
        gtk.gtk_tree_view_column_set_expand(box_column, True)
        return True
    except Exception:  # noqa: BLE001 - never break the window over a list's shape
        return False


def put_cursor_on(listbox, row: int) -> bool:
    """Make row `row` the tree view's cursor, in its first column. wx's
    SetSelection only selects the row, and GTK's tree view sets a cursor
    when it takes the focus only some of the time: after another dialog had
    been open, Filter Sessions' lists had none, and Space, which GTK applies
    to the cursor's column, ticked nothing (#873). True if set."""
    if not IS_LINUX or row < 0:
        return False
    try:
        view, libs = _tree_view(listbox)
        if view is None:
            return False
        gtk = libs[0]
        column = gtk.gtk_tree_view_get_column(view, 0)
        path = gtk.gtk_tree_path_new_from_string(str(row).encode("ascii"))
        if not path:
            return False
        try:
            gtk.gtk_tree_view_set_cursor(view, ctypes.c_void_p(path),
                                         ctypes.c_void_p(column) if column else None, False)
        finally:
            gtk.gtk_tree_path_free(ctypes.c_void_p(path))
        return True
    except Exception:  # noqa: BLE001
        return False


def cursor_of(listbox) -> tuple | None:
    """(row, has a column) of the tree view's cursor, or None. For tests."""
    if not IS_LINUX:
        return None
    try:
        view, libs = _tree_view(listbox)
        if view is None:
            return None
        gtk = libs[0]
        path, column = ctypes.c_void_p(), ctypes.c_void_p()
        gtk.gtk_tree_view_get_cursor(view, ctypes.byref(path), ctypes.byref(column))
        if not path.value:
            return None
        try:
            row = gtk.gtk_tree_path_get_indices(path)[0]
        finally:
            gtk.gtk_tree_path_free(path)
        return row, bool(column.value)
    except Exception:  # noqa: BLE001
        return None


def row_cell_children(listbox, row: int) -> int | None:
    """How many accessibles are in row `row`'s first cell (2 for a check box
    and a name together), or None. For tests."""
    if not IS_LINUX:
        return None
    try:
        accessible = _accessible(listbox)
        view, libs = _tree_view(listbox)
        if accessible is None or view is None:
            return None
        _gtk, atk, gobject, _glib = libs
        cell = atk.atk_table_ref_at(accessible, row, 0)
        if not cell:
            return None
        cell = ctypes.c_void_p(cell)
        try:
            return atk.atk_object_get_n_accessible_children(cell)
        finally:
            gobject.g_object_unref(cell)
    except Exception:  # noqa: BLE001
        return None


def rest_of(shown: str, full: str) -> str:
    """What `full` says beyond `shown`, the row's own text, so Orca doesn't
    read the row twice. Matched word by word, since a row may be written
    with marks ("Claude: ## Plan") that `full`, in words, leaves out
    ("Claude: Plan. ..."). A message's row is `full` itself (#799), so
    there's nothing more, but for a held one that has grown. All of `full` when it doesn't start with the
    row's words. Pure, for tests."""
    full = full.strip()
    if shown.strip() == full:
        return ""  # with nothing left over, not even an emoji or a quote mark
    shortened = shown.rstrip().endswith("…")  # a long first line, cut mid-word
    shown_words = [w.lower() for w in re.findall(r"\w+", shown.rstrip().rstrip("…"))]
    if not full or not shown_words:
        return full
    matches = list(re.finditer(r"\w+", full))

    def same(index: int, match) -> bool:
        word = match.group(0).lower()
        if shortened and index == len(shown_words) - 1:
            return word.startswith(shown_words[index])
        return word == shown_words[index]
    if len(matches) < len(shown_words) or not all(
            same(i, m) for i, m in enumerate(matches[:len(shown_words)])):
        return full
    last = matches[len(shown_words) - 1]
    # A word the "…" cut starts the rest, so it's spoken whole; a "…" after a
    # whole word (the cut fell on a word boundary, or the line ends in one)
    # cuts nothing, and the rest starts after the word.
    cut = shortened and len(last.group(0)) > len(shown_words[-1])
    start = last.start() if cut else last.end()
    return full[start:].lstrip(" .,;:!?—-…)]*_`").strip()


def _webkit_view_type(gobject):
    """WebKitGTK's WebKitWebView type, from the WebKitGTK wx already loaded.
    Loading one by name could bring in a second, incompatible WebKitGTK
    (libsoup 2 and 3 together, or GTK 4 into GTK 3), which aborts."""
    gobject.g_type_from_name.restype = ctypes.c_size_t
    gobject.g_type_from_name.argtypes = [ctypes.c_char_p]
    return gobject.g_type_from_name(b"WebKitWebView") or None


def focus_web_view(window) -> bool:
    """Put the focus in the web page of a ``wx.html2.WebView`` (#190 on
    Linux). wx's SetFocus focuses the scrolled window it wraps WebKitGTK's
    view in, and Orca read that as "scroll pane", greyed, never reaching
    the page. True if the page has the focus."""
    if not IS_LINUX:
        return False
    try:
        libs = _load()
        top = _widget(window) if libs else None
        if top is None:
            return False
        gtk, _atk, gobject, _glib = libs
        view_type = _webkit_view_type(gobject)
        if not view_type:
            return False

        def find(widget, depth=0):
            if gobject.g_type_check_instance_is_a(widget, view_type):
                return widget
            if depth > 8 or not gobject.g_type_check_instance_is_a(
                    widget, gtk.gtk_container_get_type()):
                return None
            for child in _list_items(gtk.gtk_container_get_children(widget)):
                found = find(ctypes.c_void_p(child), depth + 1)
                if found is not None:
                    return found
            return None

        view = find(top)
        if view is None:
            return False
        gtk.gtk_widget_grab_focus(view)
        return True
    except Exception:  # noqa: BLE001
        return False


# -- Alt on its own opens the menu bar ------------------------------------------------------
#
# GTK opens the menu bar with F10, or Alt and a menu's letter. On Windows a tap
# of Alt on its own does it, and that's the key people coming from Windows try
# first. Keys are watched with GTK's key snooper, which sees each key before
# any window does: wxGTK's own handler on the window stops the window's
# key-press-event before a handler connected after it, and wx's key events
# would need a Python filter on every event the app handles.

#: GDK's keyvals for the two Alt keys. AltGr (ISO_Level3_Shift) isn't one.
ALT_KEYS = frozenset({0xFFE9, 0xFFEA})
#: Shift, Control, Super (Mod4) and Super again: Alt with any of these held
#: isn't a tap of Alt on its own.
_OTHER_MODIFIERS = 0x1 | 0x4 | 0x40 | (1 << 26)


class AltTap:
    """Tells a tap of Alt on its own from Alt used with another key. Pure,
    for tests: fed GDK's key presses and releases, and focus changes."""

    def __init__(self):
        self._armed = False

    def press(self, keyval: int, state: int) -> None:
        # Holding Alt repeats its press, which keeps it armed; any other key
        # (Alt+F, Alt+Tab seen by the app) disarms it.
        self._armed = keyval in ALT_KEYS and not state & _OTHER_MODIFIERS

    def release(self, keyval: int, state: int) -> bool:
        """True when this release ends a tap of Alt."""
        tap = self._armed and keyval in ALT_KEYS and not state & _OTHER_MODIFIERS
        self._armed = False
        return tap

    def focus_changed(self) -> None:
        # Alt+Tab away and back: the press went to another window, and the
        # release that comes here mustn't open the menu.
        self._armed = False


class _GdkEventKey(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("window", ctypes.c_void_p),
                ("send_event", ctypes.c_int8), ("time", ctypes.c_uint32),
                ("state", ctypes.c_uint), ("keyval", ctypes.c_uint)]


# gint, as GtkKeySnoopFunc returns (and gboolean, the focus handlers', is a gint too).
_KEY_HANDLER = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)
_GDK_KEY_PRESS, _GDK_KEY_RELEASE = 8, 9
_KEPT: list = []


#: What GTK's list activates a row with: Return, the keypad's and ISO Enter.
_ENTER_KEYVALS = (0xFF0D, 0xFF8D, 0xFE34)


def activated_by() -> tuple | None:
    """What the list event being handled came from (#824): ("enter", mods),
    ("key", mods) for any other key (GTK's lists activate a row on Space too)
    or ("mouse", ()), where mods are those of "Ctrl", "Alt" and "Shift" held
    when it was pressed, in that order. None when GTK can't say. Asked of the
    event itself, as by now the keys may have been let go."""
    libs = _load()
    if libs is None:
        return None
    event = libs[0].gtk_get_current_event()
    if not event:
        return None
    try:
        key = ctypes.cast(event, ctypes.POINTER(_GdkEventKey)).contents
        if key.type != 8:  # GDK_KEY_PRESS
            return "mouse", ()
        held = tuple(name for name, bit in (("Ctrl", 4), ("Alt", 8), ("Shift", 1))
                     if key.state & bit)
        return ("enter" if key.keyval in _ENTER_KEYVALS else "key"), held
    finally:
        gdk = _load_gdk()
        if gdk is not None:
            gdk.gdk_event_free(event)  # GTK hands over a copy


_enter_watched = False
#: Every ``watch_alt_tap``'s, told of each Enter first by ``watch_enter``'s
#: snooper, which may stop it: GTK asks no snooper after one that stops a
#: key, and Alt let go after Alt+Enter would be taken for a tap of Alt.
_ALT_TAPS: list = []


def watch_enter(on_enter) -> bool:
    """Call ``on_enter(keypad, held, top)`` for each press of Enter in the
    app, before GTK gives it to any widget (#819, #827): ``keypad`` for the
    keypad's Enter, ``held`` as ``activated_by``'s, and ``top`` the window
    the key is for (the top-level window of GTK's grab, a menu's while one is
    open), as a number ``toplevel_of`` can be compared with. A true return
    stops the key there. Installed once, for the app's life; True when it is."""
    global _enter_watched
    if not IS_LINUX:
        return False
    if _enter_watched:
        return True
    try:
        libs = _load()
        if libs is None:
            return False
        gtk = libs[0]

        def snoop(grab_widget, event, _data):
            try:
                key = ctypes.cast(event, ctypes.POINTER(_GdkEventKey)).contents
                if key.type != _GDK_KEY_PRESS or key.keyval not in _ENTER_KEYVALS:
                    return False
                held = tuple(name for name, bit in (("Ctrl", 4), ("Alt", 8), ("Shift", 1))
                             if key.state & bit)
                top = gtk.gtk_widget_get_toplevel(grab_widget) if grab_widget else None
                for tap in _ALT_TAPS:
                    tap.press(key.keyval, key.state)
                return bool(on_enter(key.keyval == 0xFF8D, held, top or 0))
            except Exception:  # noqa: BLE001 - never stop a key reaching the app
                return False

        handler = _KEY_HANDLER(snoop)
        gtk.gtk_key_snooper_install(ctypes.cast(handler, ctypes.c_void_p), None)
        _KEPT.append(handler)  # GTK holds it for good, so it must stay alive
        _enter_watched = True
        return True
    except Exception:  # noqa: BLE001
        return False


def toplevel_of(window) -> int:
    """The number ``watch_enter`` gives for ``window``'s top-level window,
    or 0."""
    libs = _load()
    widget = _widget(window) if libs else None
    if widget is None:
        return 0
    return libs[0].gtk_widget_get_toplevel(widget) or 0


def watch_alt_tap(window, on_tap) -> bool:
    """Call ``on_tap()`` when Alt is pressed and released on its own in
    ``window`` (a top-level window). True when it's watched. The snooper
    stays installed for the app's life and does nothing once ``window`` is
    destroyed."""
    if not IS_LINUX:
        return False
    try:
        libs = _load()
        top = _widget(window) if libs else None
        if top is None:
            return False
        gtk, _atk, gobject, _glib = libs
        tap = AltTap()
        _ALT_TAPS.append(tap)

        def snoop(grab_widget, event, _data):
            # Every key in the app, dialogs too: only those for this window
            # count. Alt in a dialog, then Alt here, isn't a tap.
            try:
                if not window:  # destroyed (a wx window is false then)
                    return False
                key = ctypes.cast(event, ctypes.POINTER(_GdkEventKey)).contents
                ours = grab_widget and gtk.gtk_widget_get_toplevel(grab_widget) == top.value
                if not ours:
                    tap.focus_changed()
                elif key.type == _GDK_KEY_PRESS:
                    tap.press(key.keyval, key.state)
                elif key.type == _GDK_KEY_RELEASE and tap.release(key.keyval, key.state):
                    on_tap()
            except Exception:  # noqa: BLE001 - never stop a key reaching the app
                pass
            return False  # the key goes on as usual

        def focus(_widget, _event, _data):
            tap.focus_changed()
            return False

        handlers = [_KEY_HANDLER(snoop), _KEY_HANDLER(focus), _KEY_HANDLER(focus)]
        gtk.gtk_key_snooper_install(ctypes.cast(handlers[0], ctypes.c_void_p), None)
        for signal, handler in zip((b"focus-in-event", b"focus-out-event"), handlers[1:]):
            gobject.g_signal_connect_data(top, signal, ctypes.cast(handler, ctypes.c_void_p),
                                          None, None, 0)
        _KEPT.extend(handlers)  # GTK holds them for good, so they must stay alive
        return True
    except Exception:  # noqa: BLE001
        return False


def _menu_bar(window):
    """The GtkMenuBar in ``window`` (a wx.MenuBar), or None."""
    libs = _load()
    top = _widget(window) if libs else None
    if top is None:
        return None
    gtk, _atk, gobject, _glib = libs
    bar_type = gtk.gtk_menu_bar_get_type()

    def find(widget, depth=0):
        if gobject.g_type_check_instance_is_a(widget, bar_type):
            return widget
        if depth > 4 or not gobject.g_type_check_instance_is_a(
                widget, gtk.gtk_container_get_type()):
            return None
        for child in _list_items(gtk.gtk_container_get_children(widget)):
            found = find(ctypes.c_void_p(child), depth + 1)
            if found is not None:
                return found
        return None
    return find(top)


#: GDK's keyval for F10, GTK's key for the menu bar (gtk-menu-bar-accel).
_F10 = 0xFFC7


class _GdkKeymapKey(ctypes.Structure):
    _fields_ = [("keycode", ctypes.c_uint), ("group", ctypes.c_int), ("level", ctypes.c_int)]


class _GdkEventKeyFull(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("window", ctypes.c_void_p),
                ("send_event", ctypes.c_int8), ("time", ctypes.c_uint32),
                ("state", ctypes.c_uint), ("keyval", ctypes.c_uint),
                ("length", ctypes.c_int), ("string", ctypes.c_void_p),
                ("hardware_keycode", ctypes.c_uint16), ("group", ctypes.c_uint8),
                ("is_modifier", ctypes.c_uint, 1)]


_gdk = None


def _load_gdk():
    """GDK 3 with the calls ``send_key`` makes declared, or None."""
    global _gdk
    if _gdk is None:
        _gdk = False
        if _load():
            try:
                gdk = ctypes.CDLL("libgdk-3.so.0")
            except OSError:
                return None
            vp, i = ctypes.c_void_p, ctypes.c_int
            gdk.gdk_event_new.restype = vp
            gdk.gdk_event_new.argtypes = [i]
            gdk.gdk_event_free.argtypes = [vp]
            gdk.gdk_event_set_device.argtypes = [vp, vp]
            gdk.gdk_display_get_default.restype = vp
            gdk.gdk_display_get_default_seat.restype = vp
            gdk.gdk_display_get_default_seat.argtypes = [vp]
            gdk.gdk_seat_get_keyboard.restype = vp
            gdk.gdk_seat_get_keyboard.argtypes = [vp]
            gdk.gdk_keymap_get_for_display.restype = vp
            gdk.gdk_keymap_get_for_display.argtypes = [vp]
            gdk.gdk_keymap_get_entries_for_keyval.restype = ctypes.c_bool
            gdk.gdk_keymap_get_entries_for_keyval.argtypes = [
                vp, ctypes.c_uint, ctypes.POINTER(ctypes.POINTER(_GdkKeymapKey)),
                ctypes.POINTER(i)]
            gdk.gdk_window_get_toplevel.restype = vp
            gdk.gdk_window_get_toplevel.argtypes = [vp]
            libs = _load()
            libs[0].gtk_widget_get_window.restype = vp
            libs[0].gtk_widget_get_window.argtypes = [vp]
            libs[0].gtk_main_do_event.argtypes = [vp]
            libs[2].g_object_ref.restype = vp
            libs[2].g_object_ref.argtypes = [vp]
            libs[3].g_free.argtypes = [vp]
            _gdk = gdk
    return _gdk or None


def send_key(window, keyval: int, state: int = 0, release: bool = False) -> bool:
    """Give ``window`` (a top-level window) a key press or release, through
    GTK as if from the keyboard. True when it was sent."""
    if not IS_LINUX:
        return False
    try:
        gdk = _load_gdk()
        top = _widget(window) if gdk else None
        if top is None:
            return False
        gtk, _atk, gobject, glib = _load()
        target = gtk.gtk_widget_get_window(top)
        if not target:
            return False
        display = gdk.gdk_display_get_default()
        keycode = 0
        entries, count = ctypes.POINTER(_GdkKeymapKey)(), ctypes.c_int(0)
        if gdk.gdk_keymap_get_entries_for_keyval(gdk.gdk_keymap_get_for_display(display),
                                                 keyval, ctypes.byref(entries),
                                                 ctypes.byref(count)):
            if count.value:
                keycode = entries[0].keycode
            glib.g_free(ctypes.cast(entries, ctypes.c_void_p))
        event = gdk.gdk_event_new(_GDK_KEY_RELEASE if release else _GDK_KEY_PRESS)
        key = ctypes.cast(event, ctypes.POINTER(_GdkEventKeyFull)).contents
        key.window = gobject.g_object_ref(gdk.gdk_window_get_toplevel(target))
        key.keyval, key.state, key.hardware_keycode = keyval, state, keycode
        key.is_modifier = 0xFFE1 <= keyval <= 0xFFEE
        gdk.gdk_event_set_device(event, gdk.gdk_seat_get_keyboard(
            gdk.gdk_display_get_default_seat(display)))
        gtk.gtk_main_do_event(event)
        gdk.gdk_event_free(event)  # unrefs the window
        return True
    except Exception:  # noqa: BLE001
        return False


def press_menu_bar_key(window) -> bool:
    """Press F10 in ``window``: GTK puts the keyboard in its menu bar, as
    for a real F10, and Orca reads it the same way. True when it was sent."""
    return send_key(window, _F10) and send_key(window, _F10, release=True)
