# 8. MIDI Extraction

## Current State: 5 MIDI FILES EXTRACTED

5 MIDI files were found in the temp directory and saved to `resources/extracted/decoded/midi_extracted/`.

## Extraction Method via Runtime Debugging

To extract ALL MIDI files from the EXE, use the GDB MCP server to debug the game's MIDI extraction function `FUN_0040a220` at address `0x40A220`.

### GDB Breakpoints

Set breakpoints at:
```
break *0x40a220      # MIDI extraction function entry
break *0x409783      # CALL to MIDI extraction (case 3 in dispatch)
break *0x409768      # CALL to sample loading (case 0)
```

### Capturing MIDI Data Flow

At breakpoint `0x409783`:
```
eax = file offset for MIDI data (SetFilePointer parameter)
ebp = file handle
```

At breakpoint `0x40a220`:
- The function reads 4 bytes: compressed_size
- Then decompresses LZSS data  
- Then writes MIDI file as `[gamedir]\[Mid%d.mid]`

### MIDI File Structure (Decompressed)

```
Offset  Size  Description
+0x00   0x12  Padding/header (18 bytes)
+0x12   0x04  header_size (dword)
+0x16   N     Header data (N bytes)
+N      ?     MIDI data (MThd + tracks → written to .mid file)
```

## Known Data Structures

### Dispatch Function: `FUN_004096d0` at `0x4096D0`

| esi | Case | Handler | Content |
|-----|------|---------|---------|
| 0 | 0 | `FUN_00409850(param, 0x8090)` | WAV/sample loading |
| 1 | 1 | `FUN_004097c0(param)` | Unknown |
| 2 | 2 | `FUN_00409a30(param)` | Unknown |
| 3 | 3 | `FUN_0040a220(param)` | **MIDI loading** |

### Chunk Type to Channel Mapping

| Chunk | Index | Channel | Content |
|-------|-------|---------|---------|
| 0x5554 | 0 | esi=0 | WAV samples |
| 0x5555 | 1 | esi=1 | WAV samples |
| 0x5556 | 2 | esi=2 | WAV samples |
| 0x5557 | 3 | esi=3 | **MIDI track positions** |
| 0x5558 | 4 | — | Unknown |
| 0x5559 | 5 | — | Unknown |

### 0x5557 Chunks

| Location | Size | Flags | Status |
|----------|------|-------|--------|
| game_data+0x13A4A5 | 804 bytes | 0x0BE8 | Raw, 201 entries |
| game_data+0x3AAD29 | 246/369 bytes | 0x0001 | Compressed, 92 entries |

## Remaining Work

To extract ALL MIDI files without runtime debugging:
1. Decode the 0x5557 data format (appears high-entropy / obfuscated)
2. Extract file positions from the decoded data
3. Read LZSS-compressed chunks from each position
4. Decompress using `mmf_decompress_full.py`
5. Write as .mid files (skip first 0x16 + header_size bytes)

With GDB debugging, this becomes trivial: break at FUN_0040a220 and capture the file position and compressed data for each MIDI track.
