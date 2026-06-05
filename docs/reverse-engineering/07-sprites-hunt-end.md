# 7. Sprite Extraction — Investigation End

## Current State

Sprite pixel data extraction is **blocked** on finding the MMF RLE decoder function.

## What Was Investigated

### Rendering Pipeline Analysis

| Check | Result |
|-------|--------|
| `StretchDIBits` xrefs | 1 call: `FUN_00402160` at 0x402160 — dialog test pattern only |
| GDI DIB functions | No `CreateDIBSection`, `SetDIBits`, `SetDIBitsToDevice` in imports |
| DirectDraw static imports | ❌ None — `ddraw.dll` not in import table |
| `ddraw.dll` string in binary | ❌ Not found |
| `GetProcAddress` callers | 7 functions — all load extension DLLs or user32 APIs, **NOT DirectDraw** |
| Dynamic DirectDraw loading | ❌ No evidence found |
| Rendering mode | MMF internal back buffer → blitted through WinG/GDI/DirectDraw wrapper |

### RLE Pattern Search

| Pattern | Code Addr | Result |
|---------|-----------|--------|
| `CMP AL, 0xFA` | — | ❌ Not found — 0xFA is NOT the RLE marker |
| `CMP AL, 0x7F` | 0x405822, 0x407d49, etc. | ❌ Data/code misidentification or string processing |
| `TEST AL, 0x80` | 0x41d407, 0x42b45d, 0x4349c6 | ❌ Text rendering or flag checks |
| `CMP AL, 0xFC` | 0x4474a1, 0x448ffb, etc. | ❌ In resource sections, not code |

### Key Finding

The game renders through **MMF's internal back buffer** (a block of system memory), NOT through GDI/DirectDraw API calls. The RLE decoder writes pixels directly to this memory buffer. The cnc-ddraw wrapper hooks at a lower level (probably intercepting the back buffer → screen blit).

## Resume Point

To continue sprite extraction, you'll need to find the RLE decoder in Ghidra:

1. **Target function:** Look at `FUN_0040a630` (0x5555 chunk handler that loads image data) and trace the data flow from image load → display
2. **Search pattern:** In the TEXT_1 section (0x42E000-0x43A000), search for functions that:
   - Have nested loops (typical for per-pixel processing)
   - Write bytes to memory with stride (pixel scanlines)
   - Reference image dimensions (width, height)
   - Call no GDI functions (pixels go to back buffer, not DIB)
3. **Alternative:** Use the r2 command `/x a880` to find `TEST AL, 0x80` in TEXT_1 and check each hit manually

## What Resources Are Available

### Already Extracted
- 7 embedded extension DLLs in `dlls/`
- Full game metadata: 355 objects, 1298 strings, 20 frames
- 256-color palette
- Keyboard mappings (`WSADVBOLK`)
- Control chunk (decompressed to configuration data)
- 2 BMP sprites from game directory (`granade.bmp`, `smallship.bmp`)
- All 134 LZSS-compressed blocks decompressed to 5.4 MB

### Still Locked
- MMF sprite pixel data (RLE-encoded in decompressed blocks)
- Sound effects (format unknown)
- MIDI music references
- Level/event data (proprietary MMF format)
