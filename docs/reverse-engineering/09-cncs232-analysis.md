# 9. CNCS232.dll — Clickteam Runtime Library Analysis

## Overview

CNCS232.dll is the **Clickteam Multimedia Fusion / Click & Create runtime serialization library**. It is the engine behind all extension objects (`.cox`/`.ccx` files) and handles the core systems of the game engine:

| Aspect | Detail |
|--------|--------|
| **File** | `cncs232.dll` (game directory + embedded in overlay) |
| **Size** | ~300 KB, 1448 functions (1203 non-thunk) |
| **Compiler** | MSVC 5.0, x86 PE32 |
| **Image Base** | `0x10000000` |
| **Dependencies** | KERNEL32, USER32, GDI32, WINMM, MSACM32, COMCTL32 |

## Capability Map

```
CNCS232.dll
├── Graphics Subsystem (GDI32-based)
│   ├── Sprite rendering (FUN_1001c2f0, FUN_1001c4b0)
│   ├── Pixel reading via virtual dispatch
│   ├── Palette management (CreatePalette, SelectPalette, etc.)
│   └── DIB/Bitmap creation (CreateDIBitmap, CreateDIBSection)
│
├── Audio Subsystem (WINMM + MSACM32)
│   ├── Wave playback (waveOutOpen/Write/Close/PrepareHeader)
│   ├── MIDI playback (mciSendCommandA)
│   ├── Audio timer (timeSetEvent/timeKillEvent)
│   └── Audio decompression (acmStreamOpen/Convert/Close)
│
├── Control Subsystem (CTL3D)
│   ├── Ctl3dSubclassCtl/Dlg — 3D button/list/edit styling
│   ├── BtnWndProc3d, EditWndProc3d, ListWndProc3d
│   └── Custom tab proc (_CusTabProc@16)
│
├── Object Model
│   ├── Virtual dispatch with vtable-based method calls
│   ├── Reference counting ([vtable+0x30]/[vtable+0x34] lock/unlock)
│   ├── Serialization (read/write of objects to files)
│   └── Pixel reader objects with vtable at [this+0x48]
│
└── File I/O
    ├── CreateFileA, ReadFile, WriteFile, SetFilePointer
    ├── FindFirstFileA/FindNextFileA (directory enumeration)
    └── Resource loading (FindResourceA, LoadResource)
```

## Exports Summary

Among the 402+ exports (all by ordinal):

### CTL3D Control Styling (Ordinals 202-221)
```
Ctl3dSubclassCtl     — Subclass a control for 3D effects
Ctl3dSubclassDlg     — Subclass a dialog for 3D effects
Ctl3dSubclassDlgEx   — Extended dialog subclassing
Ctl3dCtlColor / Ctl3dCtlColorEx — Color message handling
Ctl3dDlgFramePaint   — Dialog frame painting
Ctl3dDlgProc         — Dialog procedure
Ctl3dBtnWndProc3d    — 3D button window procedure
Ctl3dEditWndProc3d   — 3D edit window procedure
Ctl3dListWndProc3d   — 3D listbox window procedure
...
```
These provide the "3D" chiseled/raised control look in the MMF editor.

### Custom Controls (Ordinals 214-215)
```
_CusTabProc@16     — Custom tab control procedure
_KnpDirectionProc@16 — Knob/direction control procedure
```

### Key Internal Functions

The remaining ~396 exports are all internal functions exported by ordinal only (named `FUN_XXXXXXXX` by Ghidra). Key functional groups:

#### Sprite/Image Rendering (0x1001c000 range)

| Address | Function | Purpose |
|---------|----------|---------|
| `0x1001c2f0` | `FUN_1001c2f0` | Pixel block read with bounds checking. For 8-bit: reads pixel index via `[this+0x48]+4` → palette lookup → output. For >8-bit: reads pixel value directly. |
| `0x1001c4b0` | `FUN_1001c4b0` | Nearly identical to above — alternate pixel read path. Checks `[this+0x1c]` (bpp) against 8. |
| `0x1001c650` | `FUN_1001c650` | Sprite composition/blit — handles source/dest clipping, calls `FUN_100230a1` for pixel transfer |
| `0x1001cb70` | `FUN_1001cb70` | Stretch/surface copy — calls `FUN_100231e8` |
| `0x1001bea0` | `FUN_1001bea0` | Complex sprite composition with alpha/transparency handling. Allocates temporary buffers, calls both `FUN_1001c2f0` and `FUN_1001c4b0` |

#### Object Model Methods

Functions use a consistent **vtable dispatch pattern**:
- `[vtable + 0x30]` — Lock/increment refcount
- `[vtable + 0x34]` — Unlock/decrement refcount  
- `[vtable + 0x38]` — Null/validity check
- `[vtable + 0x5c]` — Pixel reading callback (used in out-of-bounds path)
- `[vtable + 0x78]` — Composition callback
- `[vtable + 0x8c]` — Clear/fill operation
- `[vtable + 100]` — (0x64) Blit/stretch operation

The **pixel reader object** at `[this+0x48]` has:
- `vtable[0]` — Unknown (destructor?)
- `vtable[1]` (offset 4) — `ReadPixel(x, y)` — reads a single pixel from the sprite at coordinates (x, y)

This is the key abstraction: sprites are accessed through a **virtual pixel reader object** that can be:
- A **direct buffer reader** (for decompressed sprites)
- An **RLE decoder** (for compressed sprites, decoding on-the-fly)
- An **image bank reader** (for MMF's QuickBackup image bank)

## Sprite Rendering Pipeline (Inferred)

```
Game Data (compressed in overlay)
    ↓ LZSS+Huffman Decompressor (in CNCRT32.EXE)
Decompressed MMF Image Bank / QuickBackup data
    ↓ CNCS232.dll pixel reader (vtable at [this+0x48])
    ↓   For 8-bit: palette lookup at [this+0x28]
    ↓   For 16-bit: direct pixel value
Pixel values
    ↓ FUN_1001cbea0 (composition with transparency/effects)
    ↓ GDI32: CreateDIBSection / CreateCompatibleBitmap / BitBlt / StretchBlt
DirectDraw/Display Surface
```

## Media Extraction Relevance

### Graphics/Sprite Extraction

The key for sprite extraction is the **pixel reader vtable at `[this+0x48]`**:

1. **Object structure** at `[this]`:
   - `+0x00`: Vtable pointer
   - `+0x04` to `+0x0b`: Sub-object for pixel reader (`this+4` passed as `this` to pixel reader)
   - `+0x0c`: Width (left bound)
   - `+0x10`: Height (top bound)
   - `+0x14`: Right bound
   - `+0x18`: Bottom bound
   - `+0x1c`: Bits per pixel (8 or 16)
   - `+0x28`: Palette pointer (for 8-bit)
   - `+0x48`: Pixel reader vtable pointer

2. **To extract sprites without the runtime:**
   - The RLE decoder is a **type of pixel reader** — an object conforming to the `[this+0x48]` vtable contract
   - Finding the RLE pixel reader construction code would reveal the exact RLE format
   - Alternatively, use the known MMF RLE format (from CTFAK / open-source implementations)

### Audio Extraction

CNCS232 imports MSACM32 (`acmStreamOpen`, `acmStreamConvert`, `acmStreamClose`, etc.) — the Windows Audio Compression Manager. This suggests game audio may use **compressed audio formats** (ADPCM, MP3, etc.) that are decoded at runtime via ACM.

### MIDI

CNCS232 imports `mciSendCommandA` from WINMM — MIDI files are played through the Windows MCI interface, so they're stored as standard `.mid` data in the overlay.

## Key Differences from Other DLLs

Unlike the `.cox` and transition `.dll` files which are **plugin extensions** loaded by the runtime, CNCS232.dll is the **runtime itself** — it implements the core engine that the extensions call into. This is why:
- All `.cox` files import from CNCS232.dll (via ordinals)
- CNCS232.dll is loaded by the main executable (`2099_23.exe`)
- CNCS232.dll contains the full GDI rendering pipeline
- It handles both editor (CTL3D) and runtime (audio, sprite) functionality

## Next Steps for Media Extraction

1. **Identify the RLE pixel reader constructor** — trace xrefs to find where pixel reader objects are created with non-buffer vtable entries (i.e., RLE decoder vtable)
2. **Extract palette data** — find where palettes are loaded from game data and dumped
3. **Trace ACM audio decoding** — understand how compressed audio chunks are decoded
4. **Compare with CTFAK** — the open-source Clickteam Fusion Army Knife may already have implementations matching CNCS232's RLE format
5. **Re-implement the RLE decoder** — once the exact format is confirmed, write a standalone Python decoder
