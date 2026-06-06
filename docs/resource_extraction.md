# Resource Extraction: 2099_23.exe (TRIUMPH war 2221)

## Objective
Extract all embedded resources from `tools/2099_23.exe`, a Clickteam Fusion 1.5 (MMF) game (build 6480).

## Tools & Sources
- CTFAK 2.0 at `/home/szymek/repos/CTFAK2.0/`
- `ghidra-based-adpcm-decoder.py` — reverse-engineered from Ghidra project
- Ghidra analysis of: `2099_23.exe`, `kcmixer.cox`, `cncs232.dll`

## Game Identity
- **Name:** TRIUMPH (war 2221)
- **Author:** Anthony Lopes — Darksun Games
- **Format:** Clickteam Fusion 1.5 (MMF), PAME/ANSI, Build 6480

## Extracted Resources Summary

| Category | Count | Format | Status |
|----------|-------|--------|--------|
| Extension DLLs (COX) | 7 | .cox/.dll | ✅ `tools/extracted_extensions/` |
| Images (sprites) | 995 | PPM 16-bit RGB | ✅ `tools/extracted_resources/images/` |
| Sound effects | 62 | WAV 16-bit PCM | ✅ `tools/extracted_resources/sounds/` |
| Music (MIDI) | 14 | 8× fmt 1, 6× fmt 0, up to 21 tracks | ✅ `resources/extracted/music/` |
| Frames (levels) | 26 | binary | ✅ `tools/extracted_resources/frames/` |
| Fonts | 1 bank | binary | ✅ `tools/extracted_resources/fonts/` |
| Metadata | name, author | ASCII | ✅ `tools/extracted_resources/metadata.txt` |
| Global Strings | 640 B | garbled | ⚠️ `tools/extracted_resources/strings/` |
| Sound Bank (raw) | 1.6 MB | tinf-compressed ADPCM | ✅ `tools/extracted_resources/sounds/` |
| Music Bank (raw) | 116 KB | tinf-compressed | ✅ `tools/extracted_resources/music/` |

---

## Extraction Pipeline

### 1. PE Structure — Finding Fusion Data
After the last PE section (`.reloc` at file offset `0x41200`, raw size `0x4200`), appended Fusion data starts at **`0x45400`**.

### 2. Extension Data — Embedded COX/DLL Files
At `0x45400`, consecutive Extension Data chunks (id `0x222C` = 8748) contain embedded DLLs. They end with a Last Chunk marker (`0x7F7F` = 32639).

### 3. CCN Data Stream — Starting at `0xB4A92`
The PAME magic begins here, followed by 45 chunks of game data:

#### Chunk ID Map (selected)
| ID | Name | Description |
|----|------|-------------|
| 8739 | Header | App settings |
| 8740 | Name | Game title (`TRIUMPH (war 2221)`) |
| 8741 | Author | (`Anthony Lopes   Darksun Games`) |
| 8754 | GlobalValues | Int32/Float globals (not decompressed) |
| 8755 | GlobalStrings | Text strings (not decompressed) |
| 8745 | FrameItems | Object definitions |
| 13107 | Frame (×26) | Level data |
| 26214 | Images | 995 sprites |
| 26216 | Sounds | 62 audio entries |
| 26217 | Music | 1 MIDI file |

### 4. Decompression — tinf (tiny inflate)
Old-format chunks use a modified DEFLATE via CTFAK's `tinflate.c`. The key difference from standard DEFLATE:
- **Standard**: BFINAL(1) + BTYPE(2) = 3-bit block header
- **tinf**: reads 3 bits, then a 4th bit → effectively 4-bit block headers

Compiled from `/home/szymek/repos/CTFAK2.0/Core/CTFAK-Native/tinflate.c`:
```
/tmp/tinf_decompress3   <input>  <output>
/tmp/tinf_fixed         <input>  <output>  # returns actual_size
```

Both expect: `[decomp_size(u32)][deflate_data...]`
Output: `[consumed(u32)][actual_size(u32)][decompressed_data...]`

---

## Sound Extraction — MS ADPCM Decoder

### Format Discovery
The sound bank (chunk id 26216) stores entries in **OldSound** format:
```
[handle(u32)][decomp_size(u32)][tinf_deflate_data...]
```

Each decompressed entry contains:
```
[checksum(u16)][references(u32)][size(u32)][flags(u32)][reserved(u32)][nameLen(i32)]
[name(nameLen bytes)]
[format_tag(u16)][channels(u16)][sample_rate(u32)][byte_rate(u32)]
[block_align(u16)][bits_per_sample(u16)][cbSize(u16)]
[samples_per_block(u16)][num_predictors(u16)]
[coefficient_table: 7 × 4 = 28 bytes]
[ADPCM block data: ...]
```

Format tag `0x0002` = **MS ADPCM** (not IMA/DVI as initially assumed).

### MS ADPCM Block Header Layout (from Ghidra RE)
Unlike per-channel interleaving, fields are **grouped by type** across all channels:
```
[pred1(u8)][pred2(u8)]  — predictors (coeff index, 0-6)
[delta1(i16)][delta2(i16)]  — initial deltas
[samp1_1(i16)][samp1_2(i16)]  — first history samples
[samp2_1(i16)][samp2_2(i16)]  — second history samples
= 14 bytes for stereo
```

### Adaptation Table (from EXE at `0x43b208`)
```
[230, 230, 230, 230, 307, 409, 512, 614,
 768, 614, 512, 409, 307, 230, 230, 230]
```
Not the IMA adaptation table (`[-1,-1,-1,-1,2,4,6,8]`).

### Coefficient Tables (from EXE at `0x43b228`, `0x43b238`)
```
coeff1: [256, 512, 0, 192, 240, 460, 392]
coeff2: [0, -256, 0, 64, 0, -208, -232]
```

### Decoding Algorithm (faithful to `decode_ms_adpcm @ 0x00409c50`)
```
for each block:
  output sample2 (for each channel)
  output sample1 (for each channel)
  for remaining samples until samples_per_block:
    for each channel:
      read nibble (upper first, then lower) → sign-extend
      orig_delta = delta[ch]
      new_delta = (adapt[nibble & 0xF] * orig_delta) >> 8
      if new_delta < 16: new_delta = 16
      delta[ch] = new_delta
      pred = (coeff1[predictor] * sample1 + coeff2[predictor] * sample2) >> 8
      sample = clamp16(pred + nibble_signed * orig_delta)
      output sample
      sample2 = sample1, sample1 = sample
```

### All 62 Sounds — Extracted as 16-bit PCM WAV
Names match game content:
- **Voice commands:** attack, caution, defend, follow, airstrikeapprooved, blitzkrieg
- **Weapons:** GRENADE, gun2, sniper, SHATTER
- **Vehicles:** truckgo, truckcome, flyby
- **Effects:** plasma, BIGexp, energy, metalbounce, teleport

---

## Image Extraction — 995 Sprites

### Format: MMFImage
Each image:
```
[handle(u32)][decomp_size(u32)][tinf_deflate...]
```
Decompressed header:
```
[checksum(u16)][references(u32)][dataSize(u32)][width(u16)][height(u16)]
[graphicMode(u8)][flags(u8)][hotspotX/Y(u16)][actionX/Y(u16)]
```
All use **mode 6** (16-bit RGB, 5-5-5). Saved as PPM.

---

## MIDI Extraction

The Music bank (chunk 26217) contains **14 MIDI files** — 8 format-1 multi-track + 6 format-0:

| # | Name | Format | Tracks | Size | Notes |
|---|------|--------|--------|------|-------|
| 0 | JDTECHN2 | 1 | 21 | 36 KB | Sequencer/tracker credit (previously extracted) |
| 1 | BLZ_S1 | 0 | 1 | 25 KB | |
| 2 | WRVU23 | 1 | 5 | 2 KB | |
| 3 | GLOBA002 | 0 | 1 | 4 KB | Menu/global theme |
| 4 | WHATTI~ 3 | 0 | 1 | 60 KB | |
| 5 | rant | 1 | 20 | 241 KB | Main combat theme |
| 6 | Trailblaze | 1 | 19 | 364 KB | Level theme |
| 7 | ncar-mix | 1 | 16 | 45 KB | |
| 8 | shadow | 1 | 15 | 74 KB | |
| 9 | Space | 1 | 11 | 27 KB | Space level theme |
| 10 | Tempotix1 | 0 | 1 | 39 KB | |
| 11 | fo | 1 | 15 | 141 KB | |
| 12 | THEWAIT (3 | 1 | 11 | 7 KB | |
| 13 | Firehawk | 1 | 11 | 83 KB | Combat theme |

Extracted via `scripts/extract_midi.py` to `resources/extracted/music/`.

Format: MMF MusicFile with tinf compression, ASCII name headers at +0x14.

---

## CNCS232.DLL Analysis (Ghidra)

The Clickteam runtime DLL (`cncs232.dll`) handles audio playback. Analysis of `FUN_1000acd0` (the audio mixer):

- **8-bit unsigned PCM**: silence = `0x80808080` (DC bias 128)
- **16-bit signed PCM**: silence = `0` (no DC bias)
- **No ADPCM decoding** at the mixer level — decompression happens earlier

The audio data is fed as raw PCM to `waveOutWrite` after being decoded by the OldSound pathway.

---

## GlobalStrings Issue

Chunk 8755 (Global Strings) — the decompressed data (640 bytes) doesn't decode as UTF-16 string sequences. The format may differ from CTFAK's `GlobalStrings.Read` or use a different compression method. Raw data saved to `tools/extracted_resources/strings/`.

---

## Key Tools
| File | Purpose |
|------|---------|
| `/tmp/tinf_decompress3` | C decompressor from CTFAK's tinflate.c |
| `/tmp/tinf_fixed` | Fixed version returning actual_size |
| `/home/szymek/repos/triumph-war-2099/ghidra-based-adpcm-decoder.py` | Reference MS ADPCM decoder |
| `tools/extract_all.py` | Full extraction pipeline (latest version) |
| `docs/resource_extraction.md` | This document |
