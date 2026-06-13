# TRIUMPH (war 2221) — Resource Extraction

Resource extraction tools for the Clickteam Fusion 1.5 game *TRIUMPH (war 2221)* by Anthony Lopes / Darksun Games.

## Prerequisites

- Python 3.10+
- GCC (to compile the tinf decompressor)

## Quick Start

```bash
# 1. Build the tinf decompressor
bash scripts/build_tinf.sh

# 2. Extract everything (auto-extracts CCN from the game EXE)
python3 scripts/extract_all.py
```

Output goes to `resources/extracted/`:

```
resources/extracted/
  metadata.txt          — game name, author
  images/               — 995 sprites as PNG files
  frames/               — 26 level frame files (raw)
  sounds/               — 62 audio effects as WAV
  music/                — 14 background music tracks as MIDI
  fonts/                — font bank
  strings/              — global strings (raw)
```

## What Gets Extracted

| Resource | Count | Format | Description |
|----------|-------|--------|-------------|
| Sprites | 995 | PNG | 16-bit RGB (mode 6), sprite sizes vary |
| Sound effects | 62 | WAV | 16-bit PCM, decoded from MS ADPCM |
| Background music | 14 | MIDI | 8× format 1, 6× format 0, up to 21 tracks |
| Frames | 26 | binary | Level data |
| Metadata | — | text | Game name, author |

## Scripts

| Script | Purpose |
|--------|---------|
| `scripts/extract_all.py` | Extract everything: images, music, frames, metadata + sounds |
| `scripts/extract_sounds.py` | Decode sound bank to WAV (MS ADPCM → PCM) |
| `scripts/build_tinf.sh` | Compile the C-based deflate decompressor |
| `scripts/ghidra-based-adpcm-decoder.py` | Reference MS ADPCM decoder (from Ghidra RE) |

### `scripts/extract_all.py`

Extracts all resources in one pass (images, music, sounds, frames, fonts, metadata). The CCN data is automatically extracted from the game EXE if needed.

```bash
python3 scripts/extract_all.py                    # default paths
python3 scripts/extract_all.py --exe <path>       # custom EXE file (auto-extracts CCN)
python3 scripts/extract_all.py --ccn <path>       # custom CCN data file (skip EXE scan)
python3 scripts/extract_all.py --out <dir>        # custom output dir
```

### `scripts/extract_sounds.py`

Decodes the sound bank only. Uses the MS ADPCM algorithm reverse-engineered from the game's executable via Ghidra (see `ghidra-based-adpcm-decoder.py`).

```bash
python3 scripts/extract_sounds.py                 # default paths
python3 scripts/extract_sounds.py --ccn <path>    # custom CCN file
python3 scripts/extract_sounds.py --out <dir>     # custom output dir
```

## Technical Details

The game is a Clickteam Fusion 1.5 (MMF) build 6480, PAME/ANSI format.

**Decompression**: Old-format DEFLATE via tinf (tiny inflate). Uses a 4-bit block header instead of the standard 3-bit — compiled from CTFAK-Native's `tinflate.c`.

**Sound format**: Microsoft ADPCM (format tag 0x0002) with a grouped-by-type block header layout (predictors, then deltas, then sample1, then sample2). Decoded using the algorithm and tables extracted from the game EXE at addresses `0x43b208`, `0x43b228`, `0x43b238`.

**Sprite format**: MMFImage — 16-bit RGB (5-5-5), compressed per-image with tinf.

## Project Structure

```
game/                     — original game files
  cncs232.dll             — Clickteam runtime
  2099_23.exe             — game executable
resources/
  ccn_data.bin            — extracted CCN data
  extensions/             — COX/DLL extension files
  extracted/              — extracted resources
scripts/
  extract_all.py          — main extractor
  extract_sounds.py       — sound decoder
  build_tinf.sh           — tinf build script
  ghidra-based-adpcm-decoder.py — reference decoder
  tinf/                   — C decompressor source + binary
```

## References

- CTFAK 2.0: https://github.com/4d61726b/CTFAK2.0
- tinf library by Joergen Ibsen / Jibz (2003)
