"""A list's double-click, for the mouse only, and Enter in a list on Linux
going to the window's key handlers first, as on Windows and a Mac (#819,
#827).

wxGTK's list box (``src/gtk/listbox.cpp``, ``gtk_listbox_key_press_callback``)
takes Enter, with any modifier held, before any of wx's key events: on a list
with a selected row it sends ``EVT_LISTBOX_DCLICK`` and then presses the
window's default button, and no ``EVT_CHAR_HOOK`` or ``EVT_KEY_DOWN`` handler
sees the key. GTK's list also sends a double-click for Space (its
``row-activated``), though only after the key handlers have had it. So on
Linux, Enter in Express Columns' Shown columns removed the column and then
pressed OK (#819); Alt+Enter in a chat's messages read the message instead of
opening Properties (#827); Enter in a dialog's list with a default button did
the list's action twice.

``bind_double_click`` binds a list's double-click, and on Linux:

- Enter in the list is given to the window's key handlers first, as wx would
  give a key anywhere else (``EVT_CHAR_HOOK``, then ``EVT_KEY_DOWN`` on the
  list), from GTK's key snooper (``gtk_a11y.watch_enter``), which sees each
  key before any widget. One that takes it stops the key there. Otherwise GTK
  goes on as before and presses the default button, as Windows does with an
  Enter no handler took, and the double-click it sends is passed over.
- A double-click from any other key (Space) is passed over: the key handlers
  have already had it, and on Windows and a Mac it isn't a double-click.

On Windows and a Mac it's ``Bind(wx.EVT_LISTBOX_DCLICK, handler)``.
"""
from __future__ import annotations

import wx

from . import gtk_a11y

#: Set on a list bound here, which Enter is given to the key handlers in.
_BOUND = "_tcp_enter_to_key_handlers"


def bind_double_click(listbox, handler) -> None:
    """``handler(event)`` on a mouse double-click in ``listbox`` (a
    ``wx.ListBox``), and on Linux nothing else (see the module's notes)."""
    listbox.Bind(wx.EVT_LISTBOX_DCLICK, lambda event: _double_clicked(handler, event))
    if gtk_a11y.IS_LINUX:
        setattr(listbox, _BOUND, True)
        gtk_a11y.watch_enter(_enter_pressed)


def _double_clicked(handler, event) -> None:
    if gtk_a11y.IS_LINUX:
        by = gtk_a11y.activated_by()
        if by is not None and by[0] != "mouse":
            return  # a key: Enter went to the key handlers, Space has been
    handler(event)


def _has_selection(listbox) -> bool:
    """Whether wxGTK's list takes Enter for itself: only with a row selected."""
    # By its style: Ubuntu 24.04's wxPython 4.2.1 has no HasMultipleSelection.
    if listbox.GetWindowStyleFlag() & (wx.LB_MULTIPLE | wx.LB_EXTENDED):
        return bool(listbox.GetSelections())
    return listbox.GetSelection() != wx.NOT_FOUND


def _enter_pressed(keypad: bool, held: tuple, top: int) -> bool:
    """GTK's key snooper, on Enter anywhere in the app: True when it went
    to a key handler in a list bound here. Only for the window the key is
    going to, so not while a menu (a popup menu on the list) has it."""
    focus = wx.Window.FindFocus()
    if not (isinstance(focus, wx.ListBox) and getattr(focus, _BOUND, False)
            and _has_selection(focus)):
        return False
    if not top or gtk_a11y.toplevel_of(focus) != top:
        return False
    return enter_in_list(focus, keypad, held)


def enter_in_list(listbox, keypad: bool = False, held: tuple = ()) -> bool:
    """Enter, with the modifiers named in ``held`` ("Ctrl", "Alt",
    "Shift"), given to ``listbox``'s window's key handlers as wx gives a key:
    ``EVT_CHAR_HOOK`` from the list up to its top-level window, then, unless
    one took it, ``EVT_KEY_DOWN`` on the list. True when one took it."""
    for kind in (wx.wxEVT_CHAR_HOOK, wx.wxEVT_KEY_DOWN):
        event = wx.KeyEvent(kind)
        event.SetEventObject(listbox)
        event.SetId(listbox.GetId())
        event.SetKeyCode(wx.WXK_NUMPAD_ENTER if keypad else wx.WXK_RETURN)
        event.SetUnicodeKey(wx.WXK_RETURN)
        event.SetControlDown("Ctrl" in held)
        event.SetAltDown("Alt" in held)
        event.SetShiftDown("Shift" in held)
        if not listbox:
            return False  # gone with its dialog
        if listbox.HandleWindowEvent(event) and not event.IsNextEventAllowed():
            return True
    return False
