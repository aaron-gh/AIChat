"""A list's double-click is the mouse's only, and Enter in a list goes to the
window's key handlers first (#819, #827). On Linux wxGTK's list takes Enter
as a double-click before any key handler, and presses the default button
after it; GTK's key snooper gives Enter to the key handlers first
(ui/double_click.py). The snooper itself, with real GTK keys, is in
test_linux.py; real keys and Orca in tools/orca_speech.py."""
import pytest

wx = pytest.importorskip("wx")

from test_ui_hidden import _columns_dialog, env, fake_runner, frame  # noqa: F401,E402
from thechatplace.ui import double_click, gtk_a11y  # noqa: E402


@pytest.fixture
def window(app):
    frame = wx.Frame(None)
    listbox = wx.ListBox(wx.Panel(frame), choices=["One", "Two"])
    listbox.SetSelection(0)
    clicks = []
    double_click.bind_double_click(listbox, lambda event: clicks.append(event.GetInt()))
    yield frame, listbox, clicks
    frame.Destroy()


def double_click_on(listbox):
    event = wx.CommandEvent(wx.wxEVT_LISTBOX_DCLICK, listbox.GetId())
    event.SetInt(1)
    event.SetEventObject(listbox)
    listbox.GetEventHandler().ProcessEvent(event)


@pytest.mark.parametrize("linux, by, runs", [
    (False, None, True), (True, ("mouse", ()), True), (True, None, True),
    (True, ("enter", ()), False), (True, ("enter", ("Alt",)), False), (True, ("key", ()), False)])
def test_only_the_mouse_double_clicks(window, monkeypatch, linux, by, runs):
    """GTK can't always say what it came from (None): taken as the mouse, as
    before."""
    _frame, listbox, clicks = window
    monkeypatch.setattr(gtk_a11y, "IS_LINUX", linux)
    monkeypatch.setattr(gtk_a11y, "activated_by", lambda: by)
    double_click_on(listbox)
    assert clicks == ([1] if runs else [])


def test_enter_goes_to_the_windows_hook_with_what_was_held(window):
    frame, listbox, clicks = window
    hooked = []

    def hook(event):
        hooked.append((event.GetKeyCode(), event.ControlDown(), event.AltDown(),
                       event.ShiftDown(), event.GetEventObject() is listbox))
    frame.Bind(wx.EVT_CHAR_HOOK, hook)
    listbox.Bind(wx.EVT_KEY_DOWN, lambda event: hooked.append("key down"))
    assert double_click.enter_in_list(listbox, held=("Alt",)) is True
    assert double_click.enter_in_list(listbox, keypad=True, held=("Ctrl", "Shift")) is True
    assert hooked == [(wx.WXK_RETURN, False, True, False, True),
                      (wx.WXK_NUMPAD_ENTER, True, False, True, True)]
    assert clicks == []


def test_enter_no_hook_takes_goes_to_the_lists_key_down(window):
    frame, listbox, _clicks = window
    got = []
    frame.Bind(wx.EVT_CHAR_HOOK, lambda event: (got.append("hook"), event.Skip()))
    listbox.Bind(wx.EVT_KEY_DOWN, lambda event: got.append(event.GetKeyCode()))
    assert double_click.enter_in_list(listbox) is True
    assert got == ["hook", wx.WXK_RETURN]


def test_enter_nobody_takes_is_left_to_gtk(window):
    """Which presses the default button, as Windows does."""
    frame, listbox, _clicks = window
    frame.Bind(wx.EVT_CHAR_HOOK, lambda event: event.Skip())
    listbox.Bind(wx.EVT_KEY_DOWN, lambda event: event.Skip())
    assert double_click.enter_in_list(listbox) is False


def test_the_snooper_gives_enter_only_to_a_bound_list_with_a_row_selected(window, monkeypatch):
    frame, listbox, _clicks = window
    hooked = []
    frame.Bind(wx.EVT_CHAR_HOOK, lambda event: hooked.append(event.AltDown()))
    focus = [listbox]
    monkeypatch.setattr(wx.Window, "FindFocus", staticmethod(lambda: focus[0]))
    monkeypatch.setattr(gtk_a11y, "toplevel_of", lambda window: 7)
    setattr(listbox, double_click._BOUND, True)  # as bind_double_click does on Linux
    assert double_click._enter_pressed(False, ("Alt",), 7) is True
    assert hooked == [True]
    # A menu's (a popup menu over the list), or no window at all.
    assert double_click._enter_pressed(False, (), 8) is False
    assert double_click._enter_pressed(False, (), 0) is False
    # wxGTK's list leaves Enter alone with no row selected: wx gives it then.
    listbox.SetSelection(wx.NOT_FOUND)
    assert double_click._enter_pressed(False, (), 7) is False
    listbox.SetSelection(0)
    # A list with no double-click, or not a list.
    other = wx.ListBox(listbox.GetParent(), choices=["One"])
    other.SetSelection(0)
    focus[0] = other
    assert double_click._enter_pressed(False, (), 7) is False
    focus[0] = frame
    assert double_click._enter_pressed(False, (), 7) is False
    focus[0] = None
    assert double_click._enter_pressed(False, (), 7) is False
    assert hooked == [True]


def test_off_linux_enter_isnt_watched():
    if gtk_a11y.IS_LINUX:
        pytest.skip("this is Linux")
    assert gtk_a11y.watch_enter(lambda *args: True) is False
    assert gtk_a11y.toplevel_of(object()) == 0


# -- the lists themselves ------------------------------------------------------------------

def test_enter_in_shown_columns_removes_nothing(frame, monkeypatch):
    """#819: it's left to GTK, which presses OK, as Windows does; Delete
    removes. Enter in Available adds, and isn't left to OK."""
    dialog, said, _focused = _columns_dialog(frame)
    try:
        shown = dialog.fields()
        monkeypatch.setattr(wx.Window, "FindFocus", staticmethod(lambda: dialog.shown))
        assert double_click.enter_in_list(dialog.shown) is False
        assert dialog.fields() == shown and said == []
        monkeypatch.setattr(gtk_a11y, "IS_LINUX", True)
        monkeypatch.setattr(gtk_a11y, "activated_by", lambda: ("enter", ()))
        double_click_on(dialog.shown)
        assert dialog.fields() == shown and said == []
        monkeypatch.setattr(wx.Window, "FindFocus", staticmethod(lambda: dialog.available))
        assert double_click.enter_in_list(dialog.available) is True
        assert len(dialog.fields()) == len(shown) + 1 and said[-1].startswith("Started")
        # The mouse's double-click in Shown still removes.
        monkeypatch.setattr(gtk_a11y, "activated_by", lambda: ("mouse", ()))
        dialog.shown.SetSelection(0)
        double_click_on(dialog.shown)
        assert "removed" in said[-1] and len(dialog.fields()) == len(shown)
    finally:
        dialog.Destroy()


def test_alt_enter_in_the_messages_opens_properties(frame, monkeypatch):
    """#827: Enter there reads the message, Alt+Enter is Properties."""
    from test_ui_hidden import select
    select(frame, "Blocked one")
    frame.on_open_session()
    frame.chat_list.SetSelection(0)
    did = []
    monkeypatch.setattr(wx.Window, "FindFocus", staticmethod(lambda: frame.chat_list))
    monkeypatch.setattr(frame, "_run_command", did.append)
    monkeypatch.setattr(frame, "on_read_message", lambda: did.append("read"))
    assert double_click.enter_in_list(frame.chat_list, held=("Alt",)) is True
    assert double_click.enter_in_list(frame.chat_list) is True
    assert did == ["properties", "read"]
