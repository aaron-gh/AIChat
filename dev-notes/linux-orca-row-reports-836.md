# Orca and rows replaced under the focus (#836)

Linux only. Proposal and what was done for #836: going between a chat's
messages and Express, Orca 46 read the window's title and not the row the
focus was on.

## What happens

The messages list is one `wx.ListBox` (a `GtkTreeView` on Linux). Express
(#737) and a chat's messages both use it, so Go to Express (Ctrl+4) from a
message, Ctrl+4 back to a message, and Enter on a chat in Express replace
every row while the list keeps the focus. No focus event is sent, since the
focus doesn't move.

GTK reports the new row itself: setting the selection moves the tree view's
cursor, and GTK sends `object:state-changed:focused` for the row's cell and
`object:active-descendant-changed` on the list, naming that cell. Orca's debug
log from CI (main at 6cf5fe1, step "Ctrl+4, Express from a message") shows the
cell is gone by the time Orca handles the event, about 30 ms later:

```
EVENT MANAGER: object:active-descendant-changed for [table: 'Messages in Express, 2 chats'] ... (1, 0, [DEAD])
DEFAULT: Setting locus of focus to any_data [DEAD]
FOCUS MANAGER: New locus of focus ( [DEAD]) is dead. Not updating.
```

The next cell GTK makes for that row (on Down, say) is a new object. So Orca
said the window's new title (a name change on the frame) and nothing about the
row. Enter then opened a chat that hadn't been read. The same happened opening
a chat from Express: the title, "Loaded …", and not the message the focus
landed on.

Going into the list from another control is a focus change, and Orca reads
the list and its current row then, asking for it at that moment. That's why
Ctrl+4 from the reply box or the session list was never affected.

NVDA on Windows reads the new row, and not "Express" (#825). Nothing here
changes Windows or a Mac.

## Options

1. **Leave it.** The title says where you are, and the next arrow reads a row.
   But Enter acts on a row that hasn't been read.
2. **Move the focus out of the list and back at idle.** Orca would read the
   list's name, "table with N rows" and the row: more than NVDA says, and the
   focus passing through another control runs that control's focus handlers
   (Express's, the reply area's) and can be heard.
3. **Move GTK's cursor away and back at idle**, so GTK reports the row again.
   GTK reports only a change of cursor, so it needs two moves, the first to a
   row you'd hear or that wx could report as a selection.
4. **Announce the row's text** (ATK notification, or D-Bus on Orca 49 and
   later). Orca's own focus stays on the dead cell, so Where Am I, flat review
   and braille don't match what was said, and the text would be said outside
   Orca's row presentation (no description, no "selected").
5. **Report the row to ATK as the focus**, as GTK does on a cursor move, with
   a cell that's alive: `active-descendant-changed` on the list's accessible,
   carrying the selected row's cell (`atk_table_ref_at`). Done after the event
   being handled has finished (`wx.CallAfter`), when the rows are in, and only
   if the focus is still in the list.

## Chosen: 5

It is the event Orca already acts on for a list, with one object, and Orca
reads the row as it does when you arrow to it: its text, then its description
(the rest of the message, #11). Orca treats a report of the object it's
already on as no change, so where Orca has read the row (the focus moved into
the list after the rows were in), nothing is read twice.

Where it's sent (`a11y.report_focused_row`, `gtk_a11y.report_focused_row`):

- Go to Express arriving in a list that had the focus already
  (`ExpressView._express_arrive`).
- A chat's messages first arriving (`MainFrame._apply_chat`), or the line
  saying they couldn't be loaded, if the focus is in the messages list then.
  That covers Enter in Express and Ctrl+4 back to a message. It also covers a
  chat opened from the session list whose messages take long enough to load
  that Orca read "Loading messages…" when the focus arrived: the message it
  lands on is now read once it's there. A chat found by Find in All Sessions
  is left out, as its announcement already says the message.

What you hear, in order: the window's new title, then the row, then "Loaded
…" for a chat. Orca stops speech on an active-descendant change, so the title
can be cut short by the row, as NVDA reads only the row. "Loaded …" is a
polite announcement queued after the row, so it isn't cut off.

## Checked

- `tools/orca_speech.py` (CI, Orca 46 on Ubuntu 24.04): Ctrl+4 from a message
  reads Express's first chat, Ctrl+4 back reads the message you were on (also
  with the key held), and Enter in Express reads the chat's newest message.
  The same steps against main fail: only the title is said.
- `tests/test_linux.py`: the report is `active-descendant-changed` with the
  selected row's own cell.
- `tests/test_ui_go_express.py`: when the report is made, and that it isn't
  where the focus moved or isn't in the list, nor off Linux.
