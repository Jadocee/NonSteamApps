"""Controller layouts NonSteamApps makes itself, for apps that none of Valve's layouts suits.

Each layout starts from one of Valve's layouts for the Steam Deck, read from Steam's own templates folder,
and changes only what its app needs. It is written for every controller type Valve ships a Gamepad layout
for, keeping only the inputs that controller has, into ``controller_base/templates``, where Steam lists
layouts, and then assigned like Valve's own (see :mod:`controllers`).

Steam's layouts name the Menu button (≡, Start) ``button_escape`` and the View button (⧉, Select)
``button_menu``: Valve's Gamepad layouts press the gamepad's Start and Select with them, and its keyboard
layouts give the first Escape and the second Tab. :data:`MENU` and :data:`VIEW` name them as the controller does.

- **Browser**, for the Helium apps, is Web Browser with long presses added. Menu closes the tab (Ctrl+W) and
  View is Escape, which Valve's layout puts the other way round, so that holding the button that closes a tab
  quits: it sends Ctrl+Shift+W, which closes the window with all its tabs, together with Ctrl+Shift+Q, Helium's
  Exit, which a full-screen page cannot intercept (see :mod:`browser`). Holding L1 or R1 goes to the previous or
  next tab (Ctrl+Page Up and Ctrl+Page Down); short presses still go back and forward.
- **Files** starts from Web Browser. A presses only Enter (Valve's also presses Space, which toggles
  Dolphin's selection mode), Y only goes forward (Valve's also types S, which jumps to a file), the
  left stick moves the selection like the D-pad instead of scrolling, Menu closes the tab and View cancels, as
  in Browser, and holding Menu quits (Ctrl+Q).
- **Minecraft** starts from Keyboard (WASD) and Mouse, whose buttons already match Minecraft's keys. X drops
  the held item (Q), Menu pauses (Escape) and View shows the players (Tab), the stick clicks sprint
  (Ctrl) and sneak (Shift), and the bumpers step left and right along the hotbar.
- **LocalSend** starts from Web Browser and uses LocalSend's own keys: the D-pad moves between controls as
  before, A selects (Enter; Valve's also presses Space, so a button would be pressed twice), B goes back
  (Escape; LocalSend ignores the mouse's Back button), Y pastes (Ctrl+V, which sends what was copied), the
  bumpers step to the previous and next control (Shift+Tab and Tab), and holding Menu quits (Ctrl+Q).
- **Emulator**, for KytyPS5, Eden, Eden-NX2 and Lichii, starts from Gamepad with Mouse Trackpad, whose right trackpad moves
  the pointer but whose press, on a soft press like Valve's mouse layouts, is the right stick's click. It presses
  the left mouse button instead; the rest is a
  gamepad for the game. Holding View shifts the right stick and the face buttons into Web Browser's for every
  controller, for the emulators' own windows: the stick points (its click clicks), A clicks, B is Escape,
  Y is Enter and X the on-screen keyboard. Valve does not let a mode shift change triggers or bumpers.
- **Tools**, for ProtonUp-Qt, Protontricks and Winetricks, starts from Web Browser. Their windows are lists,
  check boxes and buttons, so the D-pad moves up and down a list and left and right between controls
  (Shift+Tab and Tab), A selects or ticks (Space), Y confirms (Enter) and B cancels (Escape). Valve's A presses
  both Enter and Space, which would tick a box and close its dialog at once.
- **Bitwarden** starts from Web Browser, for Bitwarden's web interface, in which the arrow keys move between
  controls by where they are on screen (Chromium's spatial navigation, see :mod:`apps`): the D-pad, and the left
  stick instead of scrolling, send them. A presses Enter, which opens a link, presses a button or sends a form
  (Space would not open the links of its sidebar), B is Escape and Y is Space, which ticks a box. Valve's A also
  presses Space, which would press a button twice. Bitwarden's shortcuts stand in for what its menu bar holds,
  which Game Mode hides (see :mod:`appmenu`): Menu opens the settings (Ctrl+,), View locks the vault (Ctrl+L),
  L1 searches it (Ctrl+F), R1 opens the password generator (Ctrl+G), and holding Menu quits (Ctrl+Q).
- **Element** and **Signal** start from Web Browser, for chat apps that move between controls with the arrow keys
  by where they are on screen (spatial navigation, see :mod:`apps`), as Bitwarden does: the D-pad and the left stick
  send them, A is Enter, B is Escape and Y is Space, and the bumpers go to the previous and next room or chat
  (Alt+Up and Alt+Down, in both). In Element, View jumps to a room (Ctrl+K) and, held, moves to the next area of the
  window (F6, its landmarks), Menu opens the user menu, with the settings (Ctrl+`), and holding it sends Browser's
  quit: Element takes Ctrl+Shift+Q as its Ctrl+Q, and a Helium window Element opened for a link closes.
  In Signal, View searches (Ctrl+F) and, held, moves to the next section (Ctrl+T), Menu opens the settings
  (Ctrl+,), and holding it quits (Ctrl+Q).
- **Discord** is the chat layout Element and Signal share, with Discord's keys: the bumpers go to the previous and
  next channel (Alt+Up and Alt+Down), View opens the Quick Switcher, which jumps to a server, channel or chat
  (Ctrl+K), Menu opens the settings, Discord's File ▸ Options (Ctrl+,), and holding it quits, its Exit (Ctrl+Q).
- **VLC** starts from Web Browser and sends VLC's keys: the D-pad moves through menus, lists and disc menus as
  before, A selects (Enter; Valve's also presses Space, VLC's play or pause), B goes back (Escape, which also leaves
  full screen), Y switches full screen (F), the bumpers jump back and forward 10 seconds (Alt+Left and Alt+Right)
  and, held, to the previous and next item (P and N), Menu plays or pauses (Space) and, held, quits (Ctrl+Q), and
  View opens a file (Ctrl+O) and, held, the playlist (Ctrl+L), with the network's shares and discs. The left stick
  still scrolls, which over the video changes the volume.
- **Bottles** is the emulator layout, with its own title, for Windows games: a gamepad for the game, with the
  right trackpad's press a left click, and View held for the windows of Bottles and the programs it runs.
- **Jellyfin** starts from Web Browser and sends Jellyfin Desktop's keys, as its Flatpak cannot reach a
  controller itself: the D-pad and the left stick move (arrow keys), A selects (Enter), B goes back
  (Escape) and, held, home (H), Y searches (Ctrl+F), the bumpers rewind and fast forward (Page Up and Page
  Down), Menu plays or pauses (Space), held, quits (Ctrl+Q), and View goes home. B's short press waits for
  its release, as Jellyfin quits when Escape is held for half a second; Valve's View, Ctrl+W, would quit at once.
- **Remote Play**, for chiaki-ng, starts from Gamepad with Mouse Trackpad and follows chiaki-ng's own layout for
  the Deck, as its guide describes it: chiaki-ng reads the gamepad as the console's controller, Menu (Start) as
  Options and View (Select) as Create. Steam keeps the controller's own Steam or PS button, so the PS button is
  Escape, chiaki-ng's key for it, on a press of the left trackpad and on a long press of View, for a controller
  without trackpads. The right trackpad is the console controller's touchpad: touching it holds the left mouse
  button, so a swipe is a swipe on the touchpad, and pressing it is T, the touchpad's press. On the Deck,
  Touchscreen Native Support is always on, so the touchscreen is the touchpad too. The back buttons are the
  guide's: L4 turns the microphone on or off (Ctrl+M), L5 ends the stream (Ctrl+Q), R4 zooms (Ctrl+Z) and R5
  stretches the picture (Ctrl+S); Steam names L4 and R4 ``button_back_left_upper`` and
  ``button_back_right_upper``, and L5 and R5 ``button_back_left`` and ``button_back_right``. Holding Menu sends
  Ctrl+Q too, which ends a stream, asking whether the console should sleep, and quits from the list of consoles.
- **YouTube** is Gamepad, which VacuumTube reads as a controller, with View held to reload YouTube: Ctrl+R,
  the Reload of the menu Electron gives an app that sets none, which VacuumTube keeps hidden. Reloading the
  home screen brings fresh recommendations. A short press is still Select, VacuumTube's volume down. The
  triggers press the gamepad's triggers, YouTube's rewind and fast forward, only when pulled all the way, and
  send nothing until then: Valve's pass on every bit of travel, which VacuumTube takes as a press from about an
  eighth of the way in, and repeats while held, so a controller resting on a cushion kept seeking.
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Tuple

from . import controllers, vdf
from .fsutil import atomic_write_bytes

PREFIX = "nonsteamapps_"
MENU = "button_escape"
VIEW = "button_menu"
_ALWAYS_ON = "always_on_action"
_QUIT_HELIUM = ["key_press LEFT_CONTROL, Quit", "key_press LEFT_SHIFT", "key_press W", "key_press Q"]
_PS_BUTTON = "key_press ESCAPE, PS button"
_NATIVE_TOUCH = "controller_action ts_n"

Change = Callable[[str, vdf.Pairs, Dict[str, vdf.Pairs]], vdf.Pairs]


def _find(pairs: vdf.Pairs, key: str):
    return next((value for name, value in pairs if name == key), None)


def _press(value: vdf.Pairs) -> vdf.Pairs:
    """The activator of an input's press: its full press, or else the one Valve gives it, such as a trackpad's soft press."""
    activators = _find(value, "activators") or []
    full = _find(activators, "Full_Press")
    if isinstance(full, list):
        return full
    return next((activator for _, activator in activators if isinstance(activator, list)), [])


def _bind(group: vdf.Pairs, button: str, bindings: List[str]) -> None:
    for name, value in _find(group, "inputs") or []:
        if name == button:
            pairs = _find(_press(value), "bindings")
            if isinstance(pairs, list):
                pairs[:] = [("binding", binding) for binding in bindings]


def _always_on(group: vdf.Pairs, binding: str) -> None:
    """Make ``binding`` the switches' always-on command, as Valve's Web Browser layout for the Deck makes Touchscreen
    Native Support (``controller_action ts_n``)."""
    inputs = _find(group, "inputs")
    if not isinstance(inputs, list):
        return
    command = [("activators", [("full_press", [("bindings", [("binding", binding)])])]), ("disabled_activators", [])]
    inputs[:] = [(name, value) for name, value in inputs if name != _ALWAYS_ON] + [(_ALWAYS_ON, command)]


def _while_touched(group: vdf.Pairs, binding: str) -> None:
    """Hold ``binding`` for as long as a trackpad is touched, as Steam's Touch command does."""
    inputs = _find(group, "inputs")
    if not isinstance(inputs, list):
        return
    touch = [("activators", [("Full_Press", [("bindings", [("binding", binding)])])])]
    inputs[:] = [(name, value) for name, value in inputs if name != "touch"] + [("touch", touch)]


def _set(pairs: vdf.Pairs, key: str, value: str) -> None:
    pairs[:] = [(name, current) for name, current in pairs if name != key] + [(key, value)]


def _hold(group: vdf.Pairs, button: str, bindings: List[str]) -> None:
    """Give ``button`` a long press; its short press then waits for the release, so holding sends only ``bindings``."""
    for name, value in _find(group, "inputs") or []:
        activators = _find(value, "activators") if name == button else None
        if not isinstance(activators, list):
            continue
        full = _find(activators, "Full_Press")
        if isinstance(full, list):
            settings = _find(full, "settings")
            if not isinstance(settings, list):
                settings = []
                full.append(("settings", settings))
            _set(settings, "interruptable", "1")
        activators[:] = [(kind, activator) for kind, activator in activators if kind != "Long_Press"]
        activators.append(("Long_Press", [("bindings", [("binding", binding) for binding in bindings])]))


def _menu_closes(group: vdf.Pairs) -> None:
    """Menu closes the tab (Ctrl+W) and View is Escape, the other way round from Valve's Web Browser layout."""
    _bind(group, MENU, ["key_press LEFT_CONTROL, Close tab", "key_press W"])
    _bind(group, VIEW, ["key_press ESCAPE, Escape"])


def _browser(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    if source == "switch":
        _menu_closes(group)
        _hold(group, MENU, _QUIT_HELIUM)
        _hold(group, "left_bumper", ["key_press LEFT_CONTROL, Previous tab", "key_press PAGE_UP"])
        _hold(group, "right_bumper", ["key_press LEFT_CONTROL, Next tab", "key_press PAGE_DOWN"])
    return group


def _stick_as_dpad(group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    """The left stick's group with the D-pad's inputs, so that the stick moves the selection as the D-pad does."""
    group = [(name, value) for name, value in group if name != "inputs"]
    group.insert(2, ("inputs", copy.deepcopy(_find(base["dpad"], "inputs"))))
    return group


def _files(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    if source == "joystick" and "dpad" in base:
        group = _stick_as_dpad(group, base)
    elif source == "button_diamond":
        _bind(group, "button_a", ["key_press RETURN, Open"])
        _bind(group, "button_y", ["mouse_button FORWARD, ▶️"])
    elif source == "switch":
        _menu_closes(group)
        _hold(group, MENU, ["key_press LEFT_CONTROL, Quit", "key_press Q"])
    return group


def _minecraft(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    if source == "button_diamond":
        _bind(group, "button_x", ["key_press Q, Drop"])
    elif source == "switch":
        _bind(group, MENU, ["key_press ESCAPE, Pause"])
        _bind(group, VIEW, ["key_press TAB, Players"])
        _bind(group, "left_bumper", ["mouse_wheel SCROLL_UP"])
        _bind(group, "right_bumper", ["mouse_wheel SCROLL_DOWN"])
    elif source == "joystick":
        _bind(group, "click", ["key_press LEFT_CONTROL, Sprint"])
    elif source == "right_joystick":
        _bind(group, "click", ["key_press LEFT_SHIFT, Sneak"])
    return group


def _localsend(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    if source == "button_diamond":
        _bind(group, "button_a", ["key_press RETURN, Select"])
        _bind(group, "button_b", ["key_press ESCAPE, Back"])
        _bind(group, "button_y", ["key_press LEFT_CONTROL, Paste", "key_press V"])
    elif source == "switch":
        _bind(group, "left_bumper", ["key_press LEFT_SHIFT", "key_press TAB, Previous"])
        _bind(group, "right_bumper", ["key_press TAB, Next"])
        _hold(group, MENU, ["key_press LEFT_CONTROL, Quit", "key_press Q"])
    return group


def _click(group: vdf.Pairs, bindings: List[str]) -> None:
    """Make a stick's press send ``bindings``, whether or not its group already has a press."""
    inputs = _find(group, "inputs")
    if not isinstance(inputs, list):
        return
    press = [("activators", [("Full_Press", [("bindings", [("binding", binding) for binding in bindings])])])]
    inputs[:] = [(name, value) for name, value in inputs if name != "click"] + [("click", press)]


def _jellyfin(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    if source == "joystick":
        if "dpad" in base:
            group = _stick_as_dpad(group, base)
        _click(group, ["key_press LEFT_CONTROL, Previous chapter", "key_press B"])
    elif source == "right_joystick":
        _click(group, ["key_press LEFT_CONTROL, Next chapter", "key_press G"])
    elif source == "left_trigger":
        group = _full_pull(group, "key_press L, Subtitles")
    elif source == "right_trigger":
        group = _full_pull(group, "key_press A, Audio track")
    elif source == "button_diamond":
        _bind(group, "button_a", ["key_press RETURN, Select"])
        _bind(group, "button_b", ["key_press ESCAPE, Back"])
        _hold(group, "button_b", ["key_press H, Home"])
        _bind(group, "button_y", ["key_press LEFT_CONTROL, Search", "key_press F"])
    elif source == "switch":
        _bind(group, MENU, ["key_press SPACE, Play or pause"])
        _hold(group, MENU, ["key_press LEFT_CONTROL, Quit", "key_press Q"])
        _bind(group, VIEW, ["key_press H, Home"])
        _bind(group, "left_bumper", ["key_press PAGE_UP, Rewind"])
        _bind(group, "right_bumper", ["key_press PAGE_DOWN, Fast forward"])
    return group


def _emulator(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    if source == "right_trackpad":
        _bind(group, "click", ["mouse_button LEFT"])
    return group


def _windows(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    if source == "button_diamond":
        _bind(group, "button_a", ["mouse_button LEFT, Click"])
        _bind(group, "button_b", ["key_press ESCAPE, Back"])
        _bind(group, "button_y", ["key_press RETURN, OK"])
    return group


def _tools(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    if source == "dpad":
        _bind(group, "dpad_west", ["key_press LEFT_SHIFT", "key_press TAB, Previous"])
        _bind(group, "dpad_east", ["key_press TAB, Next"])
    elif source == "button_diamond":
        _bind(group, "button_a", ["key_press SPACE, Select"])
        _bind(group, "button_b", ["key_press ESCAPE, Cancel"])
        _bind(group, "button_y", ["key_press RETURN, OK"])
    return group


def _full_pull(group: vdf.Pairs, binding: str) -> vdf.Pairs:
    """A trigger's group that sends ``binding`` once the trigger is pulled all the way, and nothing while it is part pulled.

    Valve's Gamepad layout passes the trigger's travel on as the gamepad's analog trigger, which a browser counts as
    pressed from about an eighth of the way in.
    """
    inputs = [("click", [("activators", [("Full_Press", [("bindings", [("binding", binding)])])])])]
    settings = [(name, value) for name, value in _find(group, "settings") or [] if name != "output_trigger"]
    kept = [(name, value) for name, value in group if name not in ("inputs", "settings")]
    return [*kept, ("inputs", inputs), ("settings", settings)]


def _press_only(group: vdf.Pairs, binding: str) -> vdf.Pairs:
    """A trackpad's group that sends ``binding`` when the pad is pressed, and nothing while it is only touched or swiped."""
    inputs = [("click", [("activators", [("Full_Press", [("bindings", [("binding", binding)])])])])]
    kept = [(name, value) for name, value in group if name not in ("mode", "inputs", "settings")]
    return [*kept, ("mode", "single_button"), ("inputs", inputs)]


def _remote_play(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    if source == "switch":
        _hold(group, MENU, ["key_press LEFT_CONTROL, End the stream", "key_press Q"])
        _hold(group, VIEW, [_PS_BUTTON])
        _bind(group, "button_back_left_upper", ["key_press LEFT_CONTROL, Microphone", "key_press M"])
        _bind(group, "button_back_left", ["key_press LEFT_CONTROL, End the stream", "key_press Q"])
        _bind(group, "button_back_right_upper", ["key_press LEFT_CONTROL, Zoom", "key_press Z"])
        _bind(group, "button_back_right", ["key_press LEFT_CONTROL, Stretch", "key_press S"])
        _always_on(group, _NATIVE_TOUCH)
    elif source == "left_trackpad":
        group = _press_only(group, _PS_BUTTON)
    elif source == "right_trackpad":
        _bind(group, "click", ["key_press T, Touchpad press"])
        _while_touched(group, "mouse_button LEFT, Touchpad")
    return group


def _youtube(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    if source == "switch":
        _hold(group, VIEW, ["key_press LEFT_CONTROL, Reload", "key_press R"])
    elif source == "left_trigger":
        group = _full_pull(group, "xinput_button TRIGGER_LEFT, Rewind")
    elif source == "right_trigger":
        group = _full_pull(group, "xinput_button TRIGGER_RIGHT, Fast forward")
    return group


def _bitwarden(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    if source == "joystick" and "dpad" in base:
        group = _stick_as_dpad(group, base)
    elif source == "button_diamond":
        _bind(group, "button_a", ["key_press RETURN, Select"])
        _bind(group, "button_b", ["key_press ESCAPE, Back"])
        _bind(group, "button_y", ["key_press SPACE, Tick"])
    elif source == "switch":
        _bind(group, MENU, ["key_press LEFT_CONTROL, Settings", "key_press COMMA"])
        _hold(group, MENU, ["key_press LEFT_CONTROL, Quit", "key_press Q"])
        _bind(group, VIEW, ["key_press LEFT_CONTROL, Lock", "key_press L"])
        _bind(group, "left_bumper", ["key_press LEFT_CONTROL, Search", "key_press F"])
        _bind(group, "right_bumper", ["key_press LEFT_CONTROL, Generator", "key_press G"])
    return group


def _chat(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    """What Element's and Signal's layouts share: arrow keys from the D-pad and the stick, Enter, Escape and Space, and the rooms or chats on the bumpers."""
    if source == "joystick" and "dpad" in base:
        group = _stick_as_dpad(group, base)
    elif source == "button_diamond":
        _bind(group, "button_a", ["key_press RETURN, Select"])
        _bind(group, "button_b", ["key_press ESCAPE, Back"])
        _bind(group, "button_y", ["key_press SPACE, Tick"])
    elif source == "switch":
        _bind(group, "left_bumper", ["key_press LEFT_ALT, Previous", "key_press UP_ARROW"])
        _bind(group, "right_bumper", ["key_press LEFT_ALT, Next", "key_press DOWN_ARROW"])
        _hold(group, MENU, ["key_press LEFT_CONTROL, Quit", "key_press Q"])
    return group


def _element(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    group = _chat(source, group, base)
    if source == "switch":
        _bind(group, MENU, ["key_press LEFT_CONTROL, User menu", "key_press BACK_TICK"])
        _hold(group, MENU, _QUIT_HELIUM)
        _bind(group, VIEW, ["key_press LEFT_CONTROL, Jump to room", "key_press K"])
        _hold(group, VIEW, ["key_press F6, Next area"])
    return group


def _signal(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    group = _chat(source, group, base)
    if source == "switch":
        _bind(group, MENU, ["key_press LEFT_CONTROL, Settings", "key_press COMMA"])
        _bind(group, VIEW, ["key_press LEFT_CONTROL, Search", "key_press F"])
        _hold(group, VIEW, ["key_press LEFT_CONTROL, Next section", "key_press T"])
    return group


def _discord(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    group = _chat(source, group, base)
    if source == "switch":
        _bind(group, MENU, ["key_press LEFT_CONTROL, Settings", "key_press COMMA"])
        _bind(group, VIEW, ["key_press LEFT_CONTROL, Quick Switcher", "key_press K"])
    return group


def _vlc(source: str, group: vdf.Pairs, base: Dict[str, vdf.Pairs]) -> vdf.Pairs:
    if source == "button_diamond":
        _bind(group, "button_a", ["key_press RETURN, Select"])
        _bind(group, "button_b", ["key_press ESCAPE, Back"])
        _bind(group, "button_y", ["key_press F, Full screen"])
    elif source == "switch":
        _bind(group, MENU, ["key_press SPACE, Play or pause"])
        _hold(group, MENU, ["key_press LEFT_CONTROL, Quit", "key_press Q"])
        _bind(group, VIEW, ["key_press LEFT_CONTROL, Open file", "key_press O"])
        _hold(group, VIEW, ["key_press LEFT_CONTROL, Playlist", "key_press L"])
        _bind(group, "left_bumper", ["key_press LEFT_ALT, Back 10 seconds", "key_press LEFT_ARROW"])
        _hold(group, "left_bumper", ["key_press P, Previous"])
        _bind(group, "right_bumper", ["key_press LEFT_ALT, Forward 10 seconds", "key_press RIGHT_ARROW"])
        _hold(group, "right_bumper", ["key_press N, Next"])
    return group


@dataclass(frozen=True)
class Shift:
    """While ``button`` of the switches is held, ``sources`` take their groups from Valve's layout ``template``, changed by ``change``."""

    button: str
    template: str
    sources: Tuple[str, ...]
    change: Change


@dataclass(frozen=True)
class Layout:
    """A layout made from Valve's ``base`` layout for the Deck, with ``change`` applied to each group it keeps.

    ``shift`` is a mode shift, built from another of Valve's layouts on the device.
    """

    slug: str
    title: str
    description: str
    base: str
    change: Change
    revision: str = "1"
    shift: Optional[Shift] = None

    def file_name(self, kind: str, slug: str = "") -> str:
        return f"{kind}_{PREFIX}{slug or self.slug}.vdf"



BROWSER = Layout(
    slug="browser",
    title="Browser (NonSteamApps)",
    description="Steam's Web Browser layout: trackpads or right stick to point, R2 to click, B to go back, X for the keyboard, Menu to close the tab, hold Menu to quit, View for Escape, hold L1 or R1 to change tabs",
    base="controller_neptune_webbrowser.vdf",
    change=_browser,
    revision="3",
)
FILES = Layout(
    slug="files",
    title="Files (NonSteamApps)",
    description="D-pad or left stick to move, A to open, B to go back, X for the keyboard, Menu to close the tab, hold Menu to quit, View to cancel",
    base="controller_neptune_webbrowser.vdf",
    change=_files,
    revision="3",
)
MINECRAFT = Layout(
    slug="minecraft",
    title="Minecraft (NonSteamApps)",
    description="Left stick to move, right stick to look, A to jump, B for the inventory, X to drop, triggers to use and attack, Menu to pause, View for the players",
    base="controller_neptune_wasd.vdf",
    change=_minecraft,
    revision="2",
)
EMULATOR = Layout(
    slug="emulator",
    title="Emulator (NonSteamApps)",
    description="Steam's Gamepad layout for games; hold View for the emulator's own windows: right stick to point, A to click, B for Escape, Y for Enter, X for the keyboard",
    base="controller_neptune_gamepad+mouse.vdf",
    change=_emulator,
    revision="4",
    shift=Shift(VIEW, "controller_neptune_webbrowser.vdf", ("right_joystick", "button_diamond"), _windows),
)
JELLYFIN = Layout(
    slug="jellyfin",
    title="Jellyfin (NonSteamApps)",
    description="D-pad or left stick to move, A to select, B to go back (hold for home), Y to search, L1 and R1 to rewind and fast forward, L2 for the next subtitles, R2 for the next audio track, L3 and R3 for the previous and next chapter, Menu to play or pause, hold Menu to quit, View for home, X for the keyboard",
    base="controller_neptune_webbrowser.vdf",
    change=_jellyfin,
    revision="3",
)
LOCALSEND = Layout(
    slug="localsend",
    title="LocalSend (NonSteamApps)",
    description="D-pad to move, A to select, B to go back, Y to paste, bumpers for the previous and next control, X for the keyboard, hold Menu to quit",
    base="controller_neptune_webbrowser.vdf",
    change=_localsend,
    revision="2",
)
TOOLS = Layout(
    slug="tools",
    title="Tools (NonSteamApps)",
    description="D-pad up and down to move in a list, left and right to go between controls, A to select, Y for OK, B to cancel, X for the keyboard",
    base="controller_neptune_webbrowser.vdf",
    change=_tools,
)
BITWARDEN = Layout(
    slug="bitwarden",
    title="Bitwarden (NonSteamApps)",
    description="D-pad or left stick to move, A to select, B to go back, Y to tick, X for the keyboard, Menu for settings, View to lock, L1 to search, R1 for the generator, hold Menu to quit",
    base="controller_neptune_webbrowser.vdf",
    change=_bitwarden,
    revision="3",
)
ELEMENT = Layout(
    slug="element",
    title="Element (NonSteamApps)",
    description="D-pad or left stick to move, A to select, B to go back, Y to tick, X for the keyboard, L1 and R1 for the previous and next room, View to jump to a room (hold for the next area), Menu for the user menu, hold Menu to quit",
    base="controller_neptune_webbrowser.vdf",
    change=_element,
)
SIGNAL = Layout(
    slug="signal",
    title="Signal (NonSteamApps)",
    description="D-pad or left stick to move, A to select, B to go back, Y to tick, X for the keyboard, L1 and R1 for the previous and next chat, View to search (hold for the next section), Menu for settings, hold Menu to quit",
    base="controller_neptune_webbrowser.vdf",
    change=_signal,
)
DISCORD = Layout(
    slug="discord",
    title="Discord (NonSteamApps)",
    description="D-pad or left stick to move, A to select, B to go back, Y to tick, X for the keyboard, L1 and R1 for the previous and next channel, View for the Quick Switcher, Menu for settings, hold Menu to quit",
    base="controller_neptune_webbrowser.vdf",
    change=_discord,
)
VLC = Layout(
    slug="vlc",
    title="VLC (NonSteamApps)",
    description="D-pad to move, A to select, B to go back, Y for full screen, X for the keyboard, L1 and R1 to jump 10 seconds (hold for the previous and next item), Menu to play or pause, hold Menu to quit, View to open a file (hold for the playlist)",
    base="controller_neptune_webbrowser.vdf",
    change=_vlc,
)
BOTTLES = Layout(
    slug="bottles",
    title="Bottles (NonSteamApps)",
    description="Steam's Gamepad layout for Windows games, with the right trackpad to point; hold View for the windows of Bottles and its programs: right stick to point, A to click, B for Escape, Y for Enter, X for the keyboard",
    base="controller_neptune_gamepad+mouse.vdf",
    change=_emulator,
    shift=Shift(VIEW, "controller_neptune_webbrowser.vdf", ("right_joystick", "button_diamond"), _windows),
)
YOUTUBE = Layout(
    slug="youtube",
    title="YouTube (NonSteamApps)",
    description="Steam's Gamepad layout, which VacuumTube reads as a controller; the triggers rewind and fast forward only when pulled all the way, and holding View reloads YouTube and refreshes its home screen",
    base="controller_neptune_gamepad_joystick.vdf",
    change=_youtube,
    revision="3",
)
REMOTE_PLAY = Layout(
    slug="remoteplay",
    title="Remote Play (NonSteamApps)",
    description="Steam's Gamepad layout for a PlayStation's games, as chiaki-ng's guide sets it up: Menu is Options and View is Create; press the left trackpad or hold View for the PS button; touch, swipe and press the right trackpad or the touchscreen as the touchpad; L4 turns the microphone on or off, L5 ends the stream, R4 zooms and R5 stretches the picture; hold Menu to end the stream and then to quit",
    base="controller_neptune_gamepad+mouse.vdf",
    change=_remote_play,
    revision="2",
)
LAYOUTS = (BITWARDEN, BOTTLES, BROWSER, DISCORD, ELEMENT, EMULATOR, FILES, JELLYFIN, LOCALSEND, MINECRAFT, REMOTE_PLAY, SIGNAL, TOOLS, VLC, YOUTUBE)


def used_by(titles: Iterable[str]) -> List[Layout]:
    """The layouts named in ``titles``, the controller layouts apps ask for."""
    wanted = set(titles)
    return [layout for layout in LAYOUTS if layout.title in wanted]


def _mappings(layout: vdf.Pairs) -> vdf.Pairs:
    mappings = _find(layout, "controller_mappings")
    if not isinstance(mappings, list):
        raise vdf.VdfError("not a controller layout")
    return mappings


def _active_groups(mappings: vdf.Pairs) -> Dict[str, vdf.Pairs]:
    """Map each input source the layout uses (``button_diamond``, ``dpad``…) to its group."""
    groups = {_find(group, "id"): group for name, group in mappings if name == "group" and isinstance(group, list)}
    preset = _find(mappings, "preset") or []
    found: Dict[str, vdf.Pairs] = {}
    for group_id, source in _find(preset, "group_source_bindings") or []:
        name, _, state = str(source).partition(" ")
        if state == "active" and group_id in groups:
            found.setdefault(name, groups[group_id])
    return found


def _inputs(group: vdf.Pairs) -> List[str]:
    return [name for name, _ in _find(group, "inputs") or []]


def _add(group: vdf.Pairs, button: str, bindings: List[str]) -> bool:
    for name, value in _find(group, "inputs") or []:
        if name == button:
            pairs = _find(_press(value), "bindings")
            if isinstance(pairs, list):
                pairs.extend(("binding", binding) for binding in bindings)
                return True
    return False


def _add_shift(shift: Shift, template: vdf.Pairs, targets: Dict[str, vdf.Pairs], body: vdf.Pairs, sources: vdf.Pairs) -> None:
    """Add ``shift``'s groups as mode shifts, and bind them to its button; leave the layout as it is when it has no such button."""
    switch_id = next((group_id for group_id, binding in sources if binding == "switch active"), None)
    switch = next((group for name, group in body if _find(group, "id") == switch_id), None)
    if switch is None or shift.button not in _inputs(switch):
        return
    groups = _active_groups(_mappings(template))
    bindings = []
    for source in shift.sources:
        if source not in targets or source not in groups:
            continue
        group = shift.change(source, copy.deepcopy(groups[source]), groups)
        group_id = str(len(sources))
        body.append(("group", [("id", group_id), *[(name, value) for name, value in group if name != "id"]]))
        sources.append((group_id, f"{source} active modeshift"))
        bindings.append(f"mode_shift {source} {group_id}")
    if bindings:
        _add(switch, shift.button, bindings)


def build(layout: Layout, base: vdf.Pairs, target: vdf.Pairs, shift: Optional[vdf.Pairs] = None) -> Optional[vdf.Pairs]:
    """``layout`` for the controller of Valve's Gamepad layout ``target``, from Valve's ``base`` layout, and ``shift``, the
    layout its mode shift comes from."""
    base_mappings, target_mappings = _mappings(base), _mappings(target)
    kind = str(_find(target_mappings, "controller_type") or "")
    if not kind.startswith("controller_"):
        return None
    same_controller = kind == _find(base_mappings, "controller_type")
    base_groups = _active_groups(base_mappings)
    body: vdf.Pairs = []
    sources: vdf.Pairs = []
    for source, target_group in _active_groups(target_mappings).items():
        if source not in base_groups:
            continue
        group = layout.change(source, copy.deepcopy(base_groups[source]), base_groups)
        if source == "switch":
            keep = set(_inputs(target_group)) | ({_ALWAYS_ON} if same_controller else set())
            inputs = _find(group, "inputs") or []
            inputs[:] = [(name, value) for name, value in inputs if name in keep]
        group_id = str(len(sources))
        body.append(("group", [("id", group_id), *[(name, value) for name, value in group if name != "id"]]))
        sources.append((group_id, f"{source} active"))
    if not sources:
        return None
    if layout.shift and shift is not None:
        _add_shift(layout.shift, shift, _active_groups(target_mappings), body, sources)
    settings = _find(base_mappings if same_controller else target_mappings, "settings") or []
    header: vdf.Pairs = [
        ("version", "3"),
        ("revision", layout.revision),
        ("title", layout.title),
        ("description", layout.description),
        ("controller_type", kind),
        ("major_revision", "0"),
        ("minor_revision", "0"),
        ("Timestamp", "0"),
    ]
    preset: vdf.Pairs = [("id", "0"), ("name", "Default"), ("group_source_bindings", sources)]
    return [("controller_mappings", [*header, *body, ("preset", preset), ("settings", copy.deepcopy(settings))])]


def _read(path: Path) -> vdf.Pairs:
    return vdf.loads_pairs(path.read_text(encoding="utf-8", errors="replace"))


def install(root: Path, layout: Layout) -> List[str]:
    """Write ``layout`` for each controller type with a Valve Gamepad layout; return the files that were missing or out of date."""
    directory = controllers.templates_dir(root)
    try:
        base = _read(directory / layout.base)
    except (OSError, vdf.VdfError):
        return []
    try:
        shift = _read(directory / layout.shift.template) if layout.shift else None
    except (OSError, vdf.VdfError):
        shift = None
    written = []
    for kind, name in sorted(controllers.find_templates(root, "Gamepad").items()):
        if kind.startswith("controller_mobile"):
            continue
        try:
            built = build(layout, base, _read(directory / name), shift)
        except (OSError, vdf.VdfError):
            continue
        if built is None:
            continue
        path = directory / layout.file_name(kind)
        text = vdf.dumps_pairs(built)
        try:
            current = path.read_text(encoding="utf-8")
        except OSError:
            current = None
        if current != text:
            atomic_write_bytes(path, text.encode("utf-8"))
            written.append(path.name)
    return written


def remove(root: Path, layout: Layout) -> List[str]:
    """Delete the files :func:`install` wrote for ``layout``; return their names."""
    directory = controllers.templates_dir(root)
    removed = []
    for path in sorted(directory.glob(layout.file_name("controller_*"))):
        path.unlink()
        removed.append(path.name)
    return removed
