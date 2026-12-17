# porta
Which program is holding port 3000? porta lists every listening TCP and UDP port on your machine next to the process ID and program name that owns it, and then politely does nothing else.

## Platform matrix

| System | Command porta runs | Notes |
|--------|--------------------|-------|
| macOS | `lsof -nP -iTCP -sTCP:LISTEN`, then `lsof -nP -iUDP` | lsof ships with the OS |
| Linux | the same two lsof commands | Install lsof if missing: `sudo apt install lsof` |
| Windows | `netstat -ano`, plus `tasklist` for names | Both are built in |

Whatever system you are on, porta asks the operating system's own tools and parses their text output. It has no driver, no extension module and no elevated helper.

## Start it

```
python3 app.py
```

From a release: download `porta.pyz` and use `python3 porta.pyz`.

Requirements are Python 3.8 or newer with Tk. For Tk on Debian and Ubuntu, install the `python3-tk` package. No third-party Python modules are used.

## Reading the table

| Column | Meaning |
|--------|---------|
| Proto | TCP or UDP |
| Address | The local address the socket is bound to. `*` or `0.0.0.0` means every interface; `127.0.0.1` or `::1` means this machine only |
| Port | Local port number |
| Pid | Process ID of the owner |
| Process | Program name as reported by the tool |
| User | Account that owns the process (not available on Windows, shown as a dash) |

Click a column heading to sort by it; click again to reverse. Port and Pid sort as numbers, everything else alphabetically. The status line below the table says how many rows are shown out of the total, and it adds a hint when you are not running with full privileges.

## Filtering

Type in the Filter box. A row stays visible when the text appears anywhere in it, ignoring case. Try `node`, `3000`, `127.0.0.1`, or `udp`. Your last filter is remembered for next time, so clear it if the table looks emptier than expected.

## Shortcuts

| Keys | Effect |
|------|--------|
| F5 | Refresh the list |
| Ctrl+F | Move the cursor into the filter box |
| Ctrl+C | Copy the selected row to the clipboard, tab-separated (when the filter box is not focused) |

## Typical uses

- **"Address already in use".** Type the port number into Filter. The matching row names the program and its PID, so you know whether it is a stale dev server of your own or something else entirely.
- **Checking what is exposed.** Sort by Address. Rows bound to `*`, `0.0.0.0` or `::` accept connections from other machines, while loopback rows do not. A database listening on every interface is worth a second look.
- **Spotting surprises.** After installing new software, refresh and scan the Process column for names you do not recognise.
- **Handing over details.** Select a row and press Ctrl+C to paste protocol, address, port, PID and name into a bug report.

## How parsing works

The parsers are plain functions that take the tool's text and return tuples, which keeps them easy to test without a window. The lsof parser reads the ninth whitespace-separated field, skips anything containing an arrow (a live connection), and decodes the `\x20` style escapes that lsof uses for spaces in program names. The netstat parser accepts TCP rows only when the state is LISTENING and accepts every UDP row. Duplicate rows, such as one process holding the same port through several file descriptors, are collapsed.

## Deliberately absent

porta cannot kill, signal, suspend or otherwise interfere with any process. There is no button for it, and the code contains no call that could do it. If you decide a program must stop, you will have the PID and name in front of you and can use your usual tools.

That decision is partly about safety and partly about scope: the point is to answer a question, not to provide a footgun.

## What you will and will not see

- Without administrator rights, lsof only reports sockets belonging to processes you own on most systems. Sockets of other users and system services may be missing. Run porta as a more privileged user to see them, but only if you understand why you need to.
- UDP has no listening state, so every bound UDP socket is listed. Expect more UDP rows than TCP rows.
- Connections that are established, rather than listening, are left out on purpose.
- The same port can appear twice, once for IPv4 and once for IPv6. These are separate sockets.
- On Windows, a process name of a dash means tasklist did not return that PID, which happens for protected system processes.
- The list is a snapshot. Press Refresh or F5 to see changes.

## When something goes wrong

| What you see | Likely cause |
|--------------|--------------|
| "lsof was not found" | Install it, then refresh |
| "netstat was not found" | The system path on Windows is unusual or restricted |
| Empty table with a hint | Nothing visible to your account is listening |
| "Could not list ports" and an error | The tool failed or timed out after 30 seconds |

In each case the window still opens and the message is shown inside it, so nothing crashes.

## Stored data

Only your last filter text is stored.

- Linux and macOS: `~/.config/porta/state.json`
- Windows: `%APPDATA%\porta\state.json`

## Questions

**Why not use psutil?** It is not in the standard library, and porta aims to run anywhere Python and Tk already do.

**Does it refresh by itself?** No. Automatic refresh would run lsof every few seconds, which can be slow and noisy on a busy machine.

**Why do some processes show truncated names?** lsof cuts names to a fixed width on some systems.

## Roadmap

- Optional auto-refresh with an interval setting.
- Show the full command line for a PID.
- Export the table to CSV.
- Support for `ss` on Linux machines that lack lsof.

## License

MIT.
