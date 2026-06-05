# 1. Executable Overview

## File Identification

```
File:      /home/szymek/.wine/drive_c/DarksunGames/WAR2099v23/2099_23.exe
Size:      4,701,852 bytes (~4.6 MB)
Type:      PE32 executable for MS Windows 4.00 (GUI), Intel i386
Format:    Portable Executable, 7 sections
Compiled:  May 3, 2000 (PE timestamp: 0x39100FC1)
File date: October 2, 2001
Image base: 0x00400000
Entry point: 0x00423BD0
Subsystem: Windows GUI
```

## Engine Detection

**Engine: Clickteam Multimedia Fusion / Click & Create v2.2.98**

Evidence from strings within the executable:

```
CompanyName:      Clickteam
FileDescription:  Multimedia Fusion Stand Alone Application
FileVersion:      2.2.98
InternalName:     CNCRT32.EXE
OriginalFilename: cncrt32.exe
LegalCopyright:   Copyright 1998 IMSI & Europress Software
```

The runtime engine (`CNCRT32.EXE`) handles loading and executing the game data appended to the PE file. Standalone MMF applications work by concatenating the game data to the runtime PE.

## PE Sections

| Section | Offset | Size | Permissions | Description |
|---------|--------|------|-------------|-------------|
| .text   | 0x400  | 179KB | R-X | Main code |
| TEXT_1  | 0x2D000| 47KB | R-X | Additional code |
| .rdata  | 0x38C00| 3KB | R-- | Read-only data |
| .data   | 0x39800| 14.6KB| RW- | Global variables |
| .idata  | 0x3D200| 7KB | RW- | Import tables |
| .rsrc   | 0x3EE00| 9KB | R-- | Resources |
| .reloc  | 0x41200| 16.5KB| R-- | Relocations |

## Game Information

From embedded strings:

- **Internal title:** `TRIUMPH (war 2221)`
- **Developer:** Anthony Lopes - Darksun Games (`sirflo@netway.at`)
- **Website:** http://sirflo.server2000.at
- **Genre:** Top-down multi-player space shooter (up to 4 players)
- **Projectiles:** bullets, grenades, plasma balls, cannon
- **Enemies:** Troops, Troop Carriers, Air Support, Tanks, Commanders, Aliens
- **Levels:** Title screen + 3 main game levels + "Inside 1st level" + "LAST LEVEL" + Debug Frame

## Ghidra Analysis

Ghidra analyzed 1,224 functions (366 named, 858 auto-generated). The code is compiled MSVC C++ with stack canaries enabled. Key DLL dependencies:

| DLL | Purpose |
|-----|---------|
| WINMM.dll | Multimedia (MIDI music) |
| GDI32.dll | Graphics |
| USER32.dll | Window management |
| CNCS232.dll | Serial/network (multiplayer) |
| ADVAPI32.dll | Security/registry |
| SHELL32.dll | Shell operations |
