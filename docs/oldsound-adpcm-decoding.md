# OldSound ADPCM Decoding

## Overview

The game WAR 2099 v2.3 stores sound effects in an internal format called "OldSound"
(Clickteam Fusion / MMF 1.5 era). The binary stores either raw PCM or Microsoft ADPCM
(format tag 0x0002) audio data, wrapped in a custom header.

The decoder at `decode_game_sound` (0x00409a30 in `2099_23.exe`) dispatches based on
the format tag embedded in the decompressed entry.

## On-Disk Format

Each sound in the bank is individually compressed with tinf (deflate). The compressed
on-disk format is:

```
s32 decompressedSize   (or absent if PeekInt32 == -1)
u8[] tinfDeflatedData
```

## Decompressed Entry Layout

After tinf decompression, each entry follows this structure (from
`tools/old_sound_decompressed.hexpat` and Ghidra analysis):

```c
struct OldSoundEntry {
    // ── Header ──
    u16  checksum;
    u32  references;
    u32  size;             // total entry size
    u32  flags;
    u32  reserved;
    s32  nameLen;
    char name[nameLen];    // entry name (Latin-1)

    // ── WAVEFORMATEX-style fields ──
    u16  formatTag;        // 1 = PCM, 2 = MS ADPCM
    u16  channels;
    u32  sampleRate;
    u32  byteRate;
    u16  blockAlign;
    u16  bitsPerSample;
    u16  cbSize;           // size of extra format data

    // ── MS ADPCM extra data (only when formatTag == 2) ──
    u16  samplesPerBlock;
    u16  numPredictors;    // low byte used, expected 7
    // Coefficient pairs (7 entries × 4 bytes):
    s16  coeff1[7];
    s16  coeff2[7];

    // ── Audio payload ──
    // chunkSize is at: waveform_off + cbSize + 0x12
    s32  chunkSize;        // total sample count (ADPCM) or byte count (PCM)
    u8   audioData[];      // ADPCM blocks or raw PCM samples
};
```

The ADPCM block data starts at `waveform_off + cbSize + 0x16` (e.g., offset 0x36
from the WAVEFORMATEX start when `cbSize` = 0x20 = 32).

## MS ADPCM Block Structure

Each block in the ADPCM stream has a per-channel header followed by 4-bit nibbles:

```
Per channel (7 bytes):
  1 byte  — predictor index (0..6)
  2 bytes — initial delta (s16, little-endian)
  2 bytes — sample1 (s16, most recent)
  2 bytes — sample2 (s16, older)
```

After the per-channel headers, ADPCM nibbles are packed 2 per byte:
- Upper nibble (bits 7:4) processed first
- Lower nibble (bits 3:0) processed second
- Each nibble is sign-extended from 4 bits to produce a signed value (-8..7)

Each block produces `samplesPerBlock` total samples (including the 2 initial samples
from the header).

## ADPCM Decode Algorithm

For each nibble per channel:

1. **Delta adaptation:**
   ```
   delta = adaptation_table[nibble & 0xF] * delta >> 8
   if delta < 16: delta = 16
   ```

2. **Prediction:**
   ```
   prediction = (coeff1 * sample1 + coeff2 * sample2) >> 8
   ```

3. **Sample reconstruction:**
   ```
   new_sample = clamp16(prediction + nibble_signed * delta)
   ```

4. **History update:**
   ```
   sample2 = sample1
   sample1 = new_sample
   ```

5. **Output:** 16-bit signed PCM sample (little-endian)

## Tables (extracted from Ghidra at addresses in `2099_23.exe`)

### Adaptation Table @ 0x43b208 (16 × s16)

```
[230, 230, 230, 230, 307, 409, 512, 614,
 768, 614, 512, 409, 307, 230, 230, 230]
```

This is a 16-entry table indexed by `nibble & 0xF`, unlike standard MS ADPCM
which uses an 8-entry table indexed by `nibble & 7`.

### Coefficient Table 1 @ 0x43b228 (7 × s16)

```
[256, 512, 0, 192, 240, 460, 392]
```

### Coefficient Table 2 @ 0x43b238 (7 × s16)

```
[0, -256, 0, 64, 0, -208, -232]
```

## Output Format

For MS ADPCM input, the decoder (`setup_adpcm_output_format` @ 0x00409ff0) creates
a 16-bit PCM WAVEFORMATEX:

| Field | Value |
|-------|-------|
| wFormatTag | 1 (PCM) |
| nChannels | Same as input |
| nSamplesPerSec | Same as input |
| wBitsPerSample | 16 |
| nBlockAlign | 2 << (channels >> 1) |
| nAvgBytesPerSec | nBlockAlign × nSamplesPerSec |

## Decoder Script

The script `ghidra-based-adpcm-decoder.py` in the project root implements the full
decoding pipeline documented here. It accepts a decompressed OldSound entry as input
and produces a standard PCM WAV file.

### Usage

```bash
python ghidra-based-adpcm-decoder.py decompressed_entry.bin output.wav
```

### Example

```bash
# Extract a decompressed entry from the sound bank, then decode
python ghidra-based-adpcm-decoder.py extracted_sound.bin alarm.wav
```

## Related Ghidra Symbols

| Function | Address | Purpose |
|----------|---------|---------|
| `decode_game_sound` | 0x00409a30 | Entry point: dispatches PCM vs ADPCM |
| `decode_ms_adpcm` | 0x00409c50 | MS ADPCM block decoder |
| `setup_adpcm_output_format` | 0x00409ff0 | Builds output WAVEFORMATEX |
| `validate_oldsound_pcm_format` | 0x0040a1e0 | Validates PCM format parameters |
| `validate_ms_adpcm_format` | 0x0040a150 | Validates MS ADPCM format + coeffs |
| `oldsound_decompress` | 0x00410410 | tinf decompression wrapper |

| Data | Address | Purpose |
|------|---------|---------|
| `g_adpcm_adaptation_table` | 0x43b208 | 16-entry adaptation table |
| `g_adpcm_coeff1_table` | 0x43b228 | 7-entry coefficient table 1 |
| `g_adpcm_coeff2_table` | 0x43b238 | 7-entry coefficient table 2 |
