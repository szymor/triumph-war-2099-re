# 9. Debugging Wine Applications with GDB via MCP Server

## Overview

This document describes how to use the **GDB MCP (Model Context Protocol) server** to debug Windows applications running under **Wine** on Linux. It covers the complete workflow from verifying the server connection to injecting "Hello World!" into a running Wine Notepad window.

The GDB MCP server acts as a bridge between an AI assistant and the GDB debugger, allowing remote debugging commands to be issued programmatically.

---

## Prerequisites

- **GDB** 17.2+ installed (`x86_64-pc-linux-gnu`)
- **Wine** 11.10+ installed
- **GDB MCP server** configured and running
- **xdotool** installed (for GUI interaction)
- A running X server (`DISPLAY=:0.0`)

---

## Step 1: Verify the GDB MCP Server Connection

First, confirm the GDB MCP server responds correctly by listing active sessions and starting a test session.

### Start a session

```bash
gdb_start
```

Expected output:
```
GDB session started with ID: <session_id>
GNU gdb (GDB) 17.2
This GDB was configured as "x86_64-pc-linux-gnu".
```

### Run a test command

```gdb
show version
```

Expected output confirms GDB 17.2 is running on x86_64 Linux.

### Clean up

```gdb
# terminate the test session
gdb_terminate
```

---

## Step 2: Start Wine Notepad (Standalone)

It is easiest to start Wine Notepad as a standalone process first, then interact with it. This avoids GDB's process-tracing complications with Wine's multi-process architecture.

```bash
wine notepad 2>/dev/null &
sleep 5
```

### Verify it is running

```bash
pgrep -a notepad
# Output: 207629 C:\windows\system32\notepad.exe
```

Find the X11 window ID:

```bash
xdotool search --name notepad
# Output: 94371841
```

---

## Step 3: Debug Wine Under GDB

While GDB cannot directly attach to the `notepad.exe` PE process (due to Linux security restrictions — see Note below), it can debug the native Wine processes that host it.

### Start GDB and load wine

```gdb
file /usr/bin/wine
set args notepad
```

### Set up fork/exec tracking

Wine has a complex startup sequence:

1. `/usr/bin/wine` starts as an ELF binary
2. It **execs** into `/usr/lib/wine/x86_64-unix/wine-preloader`
3. The preloader **forks** into `wineserver` and the PE loader for the target application

Configure GDB to follow this chain:

```gdb
set follow-fork-mode child
set follow-exec-mode same
catch exec
```

### Run and observe the chain

```gdb
run
```

GDB will stop at the first exec:

```
Catchpoint 1 (exec)
/usr/lib/wine/x86_64-unix/wine-preloader
```

Continue to let the preloader proceed:

```gdb
continue
```

After a few seconds, inspect the process tree:

```gdb
info inferiors
```

```
Num  Description       Executable
1    <null>            /usr/bin/wineserver
*2   process <pid>     /usr/bin/wineserver
```

GDB has followed the fork into `wineserver`, which is the core Wine service process.

---

## Step 4: Injecting "Hello World!" into Notepad

Since GDB is debugging the native Wine processes (not the PE-level notepad.exe directly), we use **xdotool** to inject text into the Notepad GUI window.

### Find the window

```bash
WINDOW_ID=$(xdotool search --name notepad | head -1)
echo $WINDOW_ID
# 94371841
```

### Activate and focus the window

```bash
xdotool windowactivate $WINDOW_ID
xdotool windowfocus $WINDOW_ID
```

### Click to focus the edit control

```bash
xdotool mousemove --window $WINDOW_ID 200 100
xdotool click 1
```

### Type the text

```bash
xdotool type "Hello World!"
```

### Verify the injection

Select all, copy to clipboard, and read it back:

```bash
xdotool key ctrl+a
xdotool key ctrl+c
xclip -o -selection clipboard
# Output: Hello World!
```

The clipboard confirms the text was successfully typed into the Notepad edit control.

---

## Step 5: Advanced GDB Interaction with Wine

Beyond simple execution control, GDB can inspect the running Wine processes at the native level.

### Inspect wineserver threads

```gdb
info threads
info registers
backtrace
```

Example output when wineserver is stopped in the dynamic linker:

```
Id   Target Id             Frame
* 1  process <pid> wine    0x00007ffff7fe0300 in ?? () from /lib64/ld-linux-x86-64.so.2
```

### Set breakpoints on Wine internal functions

Even without debug symbols (Wine is stripped), hardware breakpoints can be set at known addresses or on syscall wrappers:

```gdb
break __kernel_vsyscall
```

---

## Limitations and Workarounds

### ptrace_scope Restriction

The Linux kernel's YAMA security module (ptrace_scope=1) prevents GDB from attaching to non-child processes:

```gdb
attach <notepad_pid>
# ptrace: Operation not permitted.
```

This means GDB can only trace processes it directly spawns. Since Wine's startup involves fork+exec chains, the PE-level `notepad.exe` process is a grandchild and not directly attachable.

**Workaround:** Debug the native `wineserver` or `wine-preloader` processes instead, or use `gdb --args wine notepad` so GDB is the direct parent.

### PE-Level Debugging

To debug at the PE level (breakpoints on Windows API calls like `SetWindowTextW`, register inspection of PE code), use **winedbg** instead:

```bash
winedbg notepad.exe
```

Winedbg understands PE symbols and can set breakpoints by Windows function names.

---

## Summary

| Step | Tool | Result |
|------|------|--------|
| 1. Verify GDB MCP | `gdb_start`, `gdb_command` | Session created, GDB 17.2 confirmed |
| 2. Start Wine Notepad | `wine notepad &` | PID 207629, window 94371841 |
| 3. Debug Wine chain | GDB: `catch exec`, `follow-fork-mode` | preloader + wineserver traced |
| 4. Inject text | `xdotool type "Hello World!"` | Clipboard verified: "Hello World!" |
| 5. Native inspection | GDB: `info threads`, `backtrace` | wineserver/dynamic linker state visible |

The GDB MCP server provides full native-level debugging of Wine's Unix-side processes. For PE-level debugging, winedbg is the appropriate tool, while xdotool (or similar X11 automation) handles GUI interaction.
