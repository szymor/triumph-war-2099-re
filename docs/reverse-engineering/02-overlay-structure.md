# 2. Overlay Structure

## Overview

The WAR2099 standalone EXE has game data **appended** to the PE file. This is standard for Clickteam Multimedia Fusion applications — the runtime engine (`CNCRT32.EXE`) is compiled as the PE, and the game content + extensions are appended after the last PE section.

```
[PE Headers] [.text] [TEXT_1] [.rdata] [.data] [.idata] [.rsrc] [.reloc]
                                                                      ↓
                                                            OVERLAY START
                                                        (file offset 0x45400)
```

## Overlay Format

The overlay (4,318,204 bytes, ~4.2 MB at file offset `0x45400`) contains:

### 1. Embedded Extension DLLs (7 files)

The overlay begins with a directory of embedded files. Each entry:

```
Offset  Size  Field       Description
──────  ────  ─────       ───────────
+0      4     TAG         0x0000222C (MMF chunk type for embedded file list)
+4      4     SIZE        Raw data size of this entry
+8      ?     FILENAME    Null-terminated ASCII string (.cox or .dll)
?       ?     DATA        Raw file data (usually a PE DLL)
```

| # | Entry | Name | Size | Type |
|---|-------|------|------|------|
| 1 | 0x000000 | KCCLOCK.dll | 47.0 KB | Clock/Timer |
| 2 | 0x00BC14 | KCDIRECT.dll | 63.0 KB | Direction Calculator |
| 3 | 0x01B829 | KCMIXER.dll | 20.0 KB | Sound Mixer |
| 4 | 0x02083D | KCINI.dll | 21.0 KB | INI File I/O |
| 5 | 0x025C4F | KCPICA.dll | 112.0 KB | Picture/Image |
| 6 | 0x041C62 | CCTRANS.dll | 72.0 KB | Transition Effects |
| 7 | 0x053C76 | SFTRANS.dll | 110.5 KB | Screen Transitions |

After the 7th entry, an **end marker** is found:

```
0x06F68A: 7F 7F 00 00 00 00 00 00   (MMF end-of-chunk marker)
```

### 2. Application Data (3,869 KB)

Immediately after the end marker at overlay offset `0x06F692`:

```
Magic:      "PAME" (50 41 4D 45)
Signature:  0x00000300 at offset 4
Size:       3,961,866 bytes (3,869 KB)
```

This marks the actual game content. The `0x300` is verified by the runtime (`FUN_00403A30`).

## Application Data Internal Structure

The application data is organized as a tree of tagged chunks:

### Chunk Format

```
Offset  Size  Field
──────  ────  ─────
+0      2     TYPE    16-bit chunk type identifier
+2      2     FLAGS   Flags (bit 0 = 1 means compressed data)
+4      4     SIZE    Size of the chunk data
```

### Chunk Types

| Type | Handler | Description |
|------|---------|-------------|
| `0x2223`-`0x2233` | Jump table | Application-level control chunks |
| `0x222C` | Embedded file | Directory entry for embedded DLLs |
| `0x3333` | Item def | Object/item definition |
| `0x3334`-`0x3336` | Item props | Item properties |
| `0x3337` | Palette | Color palette data |
| `0x5554`-`0x5559` | Media read | Image/sound data chunks |
| `0x6666`-`0x666A` | Media seek | Position markers for media data |
| `0x7F7F` | End marker | Terminates nested reading loops |

### Record Manifest

The majority of the game data uses **622 record entries** delimited by the pattern:

```
7F 7F 00 00 00 00 00 00 44 44 01 00 ...
```

Each record contains:
- 20-byte header
- Binary property data (obfuscated by being binary, not encrypted)
- String name with the format: `ED [flags] [strlen] [name\0] FD ...`

355 named objects were identified, including:
- Scores (4-player), TOTAL MERITS
- Active objects (sprites): `Active`, `Active 2/3/4`, `smallship`, `granade`
- Enemies: `Troop`, `Troop Carrier`, `Tank`, `Commander 1-4`, `Aliens`, etc.
- Weapons: `Plasma Ball`, `Alien Spit`, `Flame`, `cannon`, `bullet`
- Doors: 1-15
- Level elements: `Breakable wall`, `glass`, `computer area`, `chemical`, `telepad`
- Spawn points: P1-P4 Spawn Points
