# Once Human AFK Keeper

A small Windows tool that keeps Once Human from marking you idle by repeating a short
keyboard or mouse action that you choose. It sends the same input you would send yourself.
It does not modify the game, read game memory, or interfere with other applications.

## What it does

- Sends selected keys or mouse buttons while Once Human is running.
- Repeats them on a fixed gap of 5 to 60 seconds, or spreads them across one minute.
- Lets you set all four slots to any keyboard key or mouse button.
- Stops immediately with a hotkey or the Stop button.
- Only targets the ONCE_HUMAN window.

## How it works

- When Once Human is focused, the tool sends real keyboard or mouse input to the game.
- **Silent background mode (default):** the tool posts keyboard messages directly to the
  Once Human window. It does not change the foreground window, move the cursor, or type
  into other applications. The game may ignore these messages.
- **Focus flash (optional):** the tool briefly brings Once Human to the front, sends the
  input, then returns you to the window you were using. This is reliable but causes a short
  fullscreen flash.
- It does not inject code, change game files, read game memory, or contact the game server.
  It is not a cheat; it only mirrors input that you configure. Use it only where the game
  and its rules allow automation.

## How it does not work

- **Silent mode can be ignored by Once Human.** If the game still marks you idle, the only
  reliable delivery method is Focus flash, or keeping the game focused. There is no
  supported Windows user-mode way to send input to this game while it is in the background
  without bringing it forward.
- **Focus flash interrupts other work.** The game becomes fullscreen for a moment before
  your previous window is restored.
- The game must be running and elevated. The tool asks for administrator permission. If you
  decline, Windows blocks input to the game.
- It only targets ONCE_HUMAN. It will not send input to a browser, another game, or another
  application.
- Game updates, anti-cheat systems, and fullscreen modes can change behavior. No result is
  guaranteed.
- Automation can violate a game's terms of service. Use it only where automation is allowed.

## Quick start

1. Install 64-bit Python 3.10 or newer with Tkinter.
2. Start Once Human and leave it running.
3. Run `Start Once Human AFK Keeper.bat`.
4. Accept the Windows UAC prompt.
5. Press **Set** on the slots you want, choose a key or mouse button, and switch the slots on.
6. Choose a timing mode and press **Start** or **F8**.

## Stop and show

| Action | Hotkey |
|---|---|
| Start or stop | `F8` or `Ctrl+Alt+F8` |
| Stop input immediately | `F9` or `Ctrl+Alt+F9` |
| Show the keeper window | `Ctrl+Alt+F10` |
| Exit the keeper | `Ctrl+Alt+Shift+F12` |

The Stop button in the window always works. The registered Ctrl+Alt hotkeys work even when
another window or Once Human is fullscreen.
