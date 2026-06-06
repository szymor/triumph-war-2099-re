# 8. MIDI Extraction

## Current State: ✅ ALL 14 MIDI FILES EXTRACTED

14 MIDI files were extracted from the Music Bank (chunk 0x6669) and saved to `resources/extracted/music/`.

## Extraction Method (Automatic Script)

Use `scripts/extract_midi.py`:

```bash
python3 scripts/extract_midi.py --ccn resources/ccn_data.bin --out resources/extracted/music/
```

The script reads the Music Bank from the CCN data, decompresses each entry using tinf
(old-format deflate), parses the MusicFile header, and writes the MIDI data as `.mid` files.

## MIDI File Storage Format

### CCN Chunk: Music Bank (0x6669)

The music bank is chunk ID `26217` (0x6669) in the CCN data stream, after the
sound bank chunk (0x6668). It uses the **Bank** format:

```csharp
// Bank structure (from CTFAK: MusicBank.cs)
struct MusicBank {
    int32 count;        // Number of entries (14 in this game)
    MusicEntry[count];  // Sequential entries
}
```

### Compressed Entry Format

Each entry is a tinf-compressed (old-format deflate) block:

```
[handle: u32 LE][deflate data...]
```

The handle is an identifier used by the game engine (MCI-driven MIDI playback).
The deflate data uses the standard tinf format: `[decomp_size: u32 LE][actual deflate data]`.

Some entries have an additional 4-byte field between the handle and the deflate data
(observed values: 1-14, appears to be a sequence counter).

### Decompressed MusicFile Format (MMF 1.5)

```
Offset  Size  Type     Description
──────  ────  ───────  ─────────────────────────────────────────
+0x00     4   u32 LE   Checksum (handle-like field)
+0x04     4   u32 LE   References (count/priority?)
+0x08     4   u32 LE   Data size (name + MIDI data)
+0x0C     4   u32 LE   Flags
+0x10     2   u16 LE   Reserved
+0x12     2   u16 LE   Name length (bytes)
+0x14     N   ASCII    Track name (nameLen bytes, null-padded to even)
+N+0x14   ?   —        MIDI data (starts with "MThd")
```

This is a simplified version of the CTFAK `MusicFile` format — MMF 1.5 uses
**ASCII names** (not UTF-16) and has a **u16 nameLen** at offset +0x12 (not u32 at +24).

## All 14 Extracted MIDI Files

| # | Name | Format | Tracks | Ticks/QN | Size | Notes |
|---|------|--------|--------|----------|------|-------|
| 0 | JDTECHN2 | 1 | 21 | 384 | 36 KB | Sequencer/tracker credit |
| 1 | BLZ_S1 | 0 | 1 | 480 | 25 KB | "Blitz" — action theme |
| 2 | WRVU23 | 1 | 5 | 480 | 2 KB | — |
| 3 | GLOBA002 | 0 | 1 | 96 | 4 KB | Menu/global theme |
| 4 | WHATTI~ 3 | 0 | 1 | 384 | 60 KB | — |
| 5 | rant | 1 | 20 | 480 | 241 KB | Main combat theme |
| 6 | Trailblaze | 1 | 19 | 240 | 364 KB | Level theme |
| 7 | ncar-mix | 1 | 16 | 384 | 45 KB | — |
| 8 | shadow | 1 | 15 | 384 | 74 KB | — |
| 9 | Space | 1 | 11 | 120 | 27 KB | Space level theme |
| 10 | Tempotix1 | 0 | 1 | 120 | 39 KB | — |
| 11 | fo | 1 | 15 | 480 | 141 KB | — |
| 12 | THEWAIT (3 | 1 | 11 | 384 | 7 KB | — |
| 13 | Firehawk | 1 | 11 | 384 | 83 KB | Combat theme |

**Total: 1.2 MB of MIDI data** — 8 format-1 multi-track + 6 format-0 single-track files.

## Alternative Extraction via Runtime (GDB Debugging)

The game's MIDI extraction function is `FUN_0040a220` at address `0x40A220`.

### GDB Breakpoints

```
break *0x40a220      # MIDI extraction function entry
break *0x409783      # CALL to MIDI extraction (case 3 in dispatch)
```

### Capturing MIDI Data Flow

At breakpoint `0x409783`:
```
eax = file offset for MIDI data (SetFilePointer parameter)
ebp = file handle
```

At breakpoint `0x40a220`:
- Reads 4 bytes: compressed_size
- Decompresses with oldsound_decompress (tinf)  
- Writes MIDI file as `[gamedir]\[Mid%d.mid]`

This runtime approach is no longer necessary since all 14 MIDI files have been
successfully extracted via static analysis of the music bank.

## Dispatch Function: `FUN_004096d0` at `0x4096D0`

| esi | Case | Handler | Content |
|-----|------|---------|---------|
| 0 | 0 | `FUN_00409850(param, 0x8090)` | WAV/sample loading |
| 1 | 1 | `FUN_004097c0(param)` | WAV/sample (OldSound) |
| 2 | 2 | `FUN_00409a30(param)` | Sound (OldSound) |
| 3 | 3 | `FUN_0040a220(param)` | **MIDI loading** |

### Chunk Type to Channel Mapping

| Chunk | Channel | Content |
|-------|---------|---------|
| 0x5554 | 0 | WAV samples |
| 0x5555 | 1 | WAV samples |
| 0x5556 | 2 | WAV samples |
| 0x5557 | 3 | **MIDI track positions** (61 offsets in CCN → file seeks) |
| 0x5558 | 4 | Unknown |
| 0x5559 | 5 | Unknown |

The 0x5557 chunk data (decompressed: 248 bytes, 62 × u32) contains the file seek
positions for each MIDI track within the EXE, used by `FUN_004096d0` to `SetFilePointer`
before calling `FUN_0040a220`.
