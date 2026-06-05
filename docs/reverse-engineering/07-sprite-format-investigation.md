# 7. Sprite Format Investigation

## Key Finding: Rendering Uses DirectDraw, NOT GDI

After tracing all calls to `StretchDIBits` in the executable, we found:
- **Only 1 call** to `StretchDIBits` exists, at `0x0040225F`
- This call is inside `FUN_00402160` — a utility that renders a **32×32 test pattern** (filled with `0x77777777`) for the keyboard config dialog
- **The main game rendering does NOT use GDI**

Instead, the game uses **DirectDraw** (confirmed by `ddraw.ini` from cnc-ddraw). DirectDraw functions are loaded dynamically via `LoadLibrary`/`GetProcAddress` (DDRAW.DLL is not in the static import table).

## Rendering Pipeline (Inferred)

```
Game Data (compressed LZSS chunks)
    ↓ LZSS Decompressor (tools/mmf_decompress_full.py)
Decompressed MMF internal format
    ↓ MMF Object Serialization Parser (in EXE)
Active Object (sprite) with RLE-encoded pixels
    ↓ RLE Pixel Decoder (function NOT YET IDENTIFIED)
Raw bitmap pixels (RGB565 or palette-indexed)
    ↓ DirectDraw Surface Lock/Unlock
DirectDraw Surface
    ↓ Blit/BltFast to Primary Surface
Screen
```

## What Was Found

| Item | Address/File | Status |
|------|-------------|--------|
| `StretchDIBits` import | GDI32 IAT entry #6 | ✅ Found (RVA 0x42934) |
| Only caller | `FUN_00402160` at 0x402160 | ✅ Utility function only |
| Game rendering API | DirectDraw (dynamic load) | ✅ Confirmed by ddraw.ini |
| Object callbacks | `.rdata` at 0x039C00 | ✅ Found (CreateRunObject, etc.) |
| Extension DLLs | 7 extracted | ✅ From overlay |
| RLE pixel decoder | Unknown function | ❌ Not found |

## To Find the RLE Decoder

The RLE pixel decoder loads sprites from the game data into DirectDraw surfaces. To find it:

1. **Search for `DirectDrawCreate`** calls (loaded via `GetProcAddress` after `LoadLibraryA("ddraw.dll")`)
2. **Search for `Lock`/`Unlock`** calls on DirectDraw surfaces (where pixel data is written)
3. **Search for the object callback dispatcher** — the code that iterates through Active Objects and calls their `DisplayRunObject`. This will show how sprite pixel data flows from the game data to the display surface.

The critical function would be the one that:
- Takes RLE-encoded sprite data from the game's object tree
- Decodes it pixel by pixel into a temporary buffer
- Calls `IDirectDrawSurface::Lock` to get a surface pointer
- Copies decoded pixels to the locked surface
- Calls `IDirectDrawSurface::Unlock`

This function exists in `CNCRT32.EXE` (the runtime), not in the extension DLLs. It's somewhere in the .text or TEXT_1 sections.
