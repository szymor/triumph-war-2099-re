#!/usr/bin/env python3
"""
OldSound → WAV Decoder (MS ADPCM)

Reverse-engineered from 2099_23.exe via Ghidra project analysis.

Tables extracted from:
  0x43b208 — MS ADPCM adaptation table (16 × short)
  0x43b228 — Coeff1 table (7 × short)
  0x43b238 — Coeff2 table (7 × short)

Algorithm reconstructed from:
  decode_game_sound   @ 0x00409a30  — sound dispatcher
  decode_ms_adpcm     @ 0x00409c50  — MS ADPCM block decoder
  setup_adpcm_output_format @ 0x00409ff0 — WAVEFORMATEX builder

Usage:
  python ghidra-based-adpcm-decoder.py <input> [output.wav]

  input    — decompressed OldSound entry  OR  sound_bank.bin
  output   — optional WAV path (required if input is an entry)
"""

from __future__ import annotations
import struct
import sys
import os

# ─────────────────────────────────────────────────────────────────────
# Tables extracted from Ghidra (see docstring for addresses)
# ─────────────────────────────────────────────────────────────────────

ADAPTATION_TABLE = [
    230, 230, 230, 230, 307, 409, 512, 614,
    768, 614, 512, 409, 307, 230, 230, 230,
]

COEFF1_TABLE = [256, 512, 0, 192, 240, 460, 392]
COEFF2_TABLE = [0, -256, 0, 64, 0, -208, -232]

# ─────────────────────────────────────────────────────────────────────
# Low-level helpers
# ─────────────────────────────────────────────────────────────────────

def _u16(data: bytes, off: int) -> int:
    return struct.unpack_from("<H", data, off)[0]

def _u32(data: bytes, off: int) -> int:
    return struct.unpack_from("<I", data, off)[0]

def _s16(data: bytes, off: int) -> int:
    return struct.unpack_from("<h", data, off)[0]

def clamp16(x: int) -> int:
    if x < -0x8000:
        return -0x8000
    if x > 0x7FFF:
        return 0x7FFF
    return x

# ─────────────────────────────────────────────────────────────────────
# MS ADPCM decoder (faithful to 00409c50)
# ─────────────────────────────────────────────────────────────────────

def decode_ms_adpcm(
    fmt_tag: int,
    channels: int,
    sample_rate: int,
    bits_per_sample: int,
    samples_per_block: int,
    coef1: list[int],
    coef2: list[int],
    adpcm_data: bytes,
    total_samples: int,
) -> bytearray:
    """
    Decode MS ADPCM blocks → 16-bit PCM interleaved bytearray.

    Mirrors decode_ms_adpcm @ 00409c50.
    """
    out = bytearray()
    num_predictors = len(coef1)  # 7
    off = 0
    block_header_size = channels * 7  # predictor(1) + delta(2) + s1(2) + s2(2)

    while off + block_header_size <= len(adpcm_data):
        # ── Block header: fields are grouped by type, not per-channel ──
        # Layout: pred[0..ch-1], delta[0..ch-1], s1[0..ch-1], s2[0..ch-1]
        # Each group: 1 byte predictor per channel, then 2-byte values per channel
        ch_pred: list[int] = []
        ch_delta: list[int] = []
        ch_s1: list[int] = []
        ch_s2: list[int] = []

        if off + channels > len(adpcm_data):
            break
        for ch in range(channels):
            predictor = adpcm_data[off]
            off += 1
            if predictor >= num_predictors:
                return out  # early exit
            ch_pred.append(predictor)

        if off + channels * 6 > len(adpcm_data):
            break
        for ch in range(channels):
            ch_delta.append(_s16(adpcm_data, off))
            off += 2
        for ch in range(channels):
            ch_s1.append(_s16(adpcm_data, off))
            off += 2
        for ch in range(channels):
            ch_s2.append(_s16(adpcm_data, off))
            off += 2

        if len(ch_pred) != channels:
            break

        local_coef1 = [coef1[p] for p in ch_pred]
        local_coef2 = [coef2[p] for p in ch_pred]

        # ── Output initial samples (sample2, sample1 per channel) ──
        for ch in range(channels):
            out += struct.pack("<h", ch_s2[ch])
        for ch in range(channels):
            out += struct.pack("<h", ch_s1[ch])

        samples_written = 2
        # Nibble state: tracks the byte read state.
        # is_upper_nibble=True means the next nibble to process is the
        # upper 4 bits of the current byte (read a new byte).
        # is_upper_nibble=False means process the lower nibble saved
        # from the last byte read.
        # We track both the unsigned nibble (for adaptation table index)
        # and sign-extended nibble (for delta multiplication), matching
        # the decompiled code's nibble_val vs tmp_nibble split.
        need_new_byte = True
        nibble_val = 0       # unsigned nibble for table index (nibble_val & 0xF)
        nibble_signed = 0    # sign-extended for delta multiply

        # ── Process remaining nibbles ──
        while samples_written < samples_per_block:
            for ch in range(channels):
                if need_new_byte:
                    if off >= len(adpcm_data):
                        return out
                    byte_val = adpcm_data[off]
                    # Upper nibble: sign-extend (same as (signed char)byte >> 4)
                    up_val = (byte_val >> 4) & 0xF
                    if up_val & 8:
                        nibble_signed = up_val - 16
                    else:
                        nibble_signed = up_val
                    # Lower nibble: saved for next iteration, sign-extended
                    # (same as (short)((short)(char)byte << 12) >> 12)
                    lo_val = byte_val & 0xF
                    if lo_val & 8:
                        next_nibble_signed = lo_val - 16
                    else:
                        next_nibble_signed = lo_val
                    nibble_val = up_val
                    off += 1
                    need_new_byte = False
                else:
                    nibble_signed = next_nibble_signed
                    nibble_val = lo_val  # lo_val still valid from prior byte read
                    need_new_byte = True

                # ── Adaptation step ──
                # Original delta saved BEFORE adaptation (used in sample
                # reconstruction below — see [ESP+0x20] in asm).
                orig_delta = ch_delta[ch]
                ad_val = ADAPTATION_TABLE[nibble_val & 0xF]
                new_delta = (ad_val * orig_delta) >> 8
                if new_delta < 0x10:
                    new_delta = 0x10
                ch_delta[ch] = new_delta

                # ── Prediction ──
                c1 = local_coef1[ch]
                c2 = local_coef2[ch]
                pred = (c1 * ch_s1[ch] + c2 * ch_s2[ch]) >> 8
                new_sample = clamp16(pred + nibble_signed * orig_delta)

                # ── Output ──
                out += struct.pack("<h", new_sample)

                # ── History slide ──
                ch_s2[ch] = ch_s1[ch]
                ch_s1[ch] = new_sample

            samples_written += 1

    return out


# ─────────────────────────────────────────────────────────────────────
# OldSound entry parser
# ─────────────────────────────────────────────────────────────────────

def parse_oldsound_entry(data: bytes) -> dict:
    """
    Parse a decompressed OldSound entry.

    Layout (from hexpat + Ghidra analysis):

      Offset  Field
      ──────  ─────────────────────────────
      0x00    checksum       (u16)
      0x02    references     (u32)
      0x06    size           (u32)   — total entry size including header
      0x0A    flags          (u32)
      0x0E    reserved       (u32)
      0x12    nameLen        (s32)
      0x16    name[nameLen]  (char[])
              ── WAVEFORMATEX-style fields ──
      0x16    formatTag      (u16)
      0x18    channels       (u16)
      0x1A    sampleRate     (u32)
      0x1E    byteRate       (u32)
      0x22    blockAlign     (u16)
      0x24    bitsPerSample  (u16)
      0x26    padding/cbSize (u16)
              ── MS ADPCM extra format data ──
      0x28    samplesPerBlock (u16)
      0x2A    numPredictors   (u8 low byte)
      0x2B    (high byte)
              ── Coefficient table (7 entries × 4 bytes) ──
      0x2C    coef[0].coeff1 (s16)
      0x2E    coef[0].coeff2 (s16)
      ...     (7 entries, 28 bytes total, ends at 0x48)
              ── ADPCM data offset depends on cbSize ──
      cbSize+0x12  chunkSize (s32) — ADPCM total samples
      cbSize+0x16  ADPCM block data

    """
    off = 0
    entry = {}
    entry["checksum"] = _u16(data, off); off += 2
    entry["references"] = _u32(data, off); off += 4
    entry["size"] = _u32(data, off); off += 4
    entry["flags"] = _u32(data, off); off += 4
    entry["reserved"] = _u32(data, off); off += 4
    name_len = struct.unpack_from("<i", data, off)[0]; off += 4

    if name_len < 0 or name_len > 4096:
        raise ValueError(f"nameLen out of range: {name_len}")

    entry["name"] = data[off:off + name_len].rstrip(b"\x00").decode("latin-1", errors="replace")
    off += name_len

    # The data after the name is the WAVEFORMATEX-style structure
    waveform_off = off  # byte offset where WAVEFORMATEX starts

    fmt_tag = _u16(data, off); off += 2
    channels = _u16(data, off); off += 2
    sample_rate = _u32(data, off); off += 4
    byte_rate = _u32(data, off); off += 4
    block_align = _u16(data, off); off += 2
    bits_per_sample = _u16(data, off); off += 2
    cb_size = _u16(data, off); off += 2

    entry["formatTag"] = fmt_tag
    entry["channels"] = channels
    entry["sampleRate"] = sample_rate
    entry["byteRate"] = byte_rate
    entry["blockAlign"] = block_align
    entry["bitsPerSample"] = bits_per_sample
    entry["cbSize"] = cb_size

    if fmt_tag == 2:  # MS ADPCM
        samples_per_block = _u16(data, off); off += 2
        num_predictors = data[off]; off += 2  # skip 2 bytes (u16, but we only use low byte)
        entry["samplesPerBlock"] = samples_per_block
        entry["numPredictors"] = num_predictors

        coef1_list = []
        coef2_list = []
        for _ in range(num_predictors):
            c1 = _s16(data, off); off += 2
            c2 = _s16(data, off); off += 2
            coef1_list.append(c1)
            coef2_list.append(c2)
        entry["coef1"] = coef1_list
        entry["coef2"] = coef2_list

    # chunkSize = *(uint*)(sound_info + cbSize + 0x12)
    # With sound_info = waveform_off
    chunk_size_off = waveform_off + cb_size + 0x12
    chunk_size = _u32(data, chunk_size_off)
    entry["chunkSize"] = chunk_size  # total samples for ADPCM

    # ADPCM data starts at waveform_off + cb_size + 0x16
    adpcm_data_off = waveform_off + cb_size + 0x16
    entry["adpcmData"] = data[adpcm_data_off:]
    entry["adpcmDataOffset"] = adpcm_data_off

    return entry


# ─────────────────────────────────────────────────────────────────────
# WAV writer
# ─────────────────────────────────────────────────────────────────────

def write_wav(path: str, pcm_data: bytes, channels: int, sample_rate: int, bits_per_sample: int) -> None:
    """Write a standard PCM WAV file."""
    bytes_per_sample = bits_per_sample // 8
    data_size = len(pcm_data)
    block_align = channels * bytes_per_sample
    byte_rate = sample_rate * block_align

    with open(path, "wb") as f:
        # RIFF header
        f.write(b"RIFF")
        f.write(struct.pack("<I", 36 + data_size))
        f.write(b"WAVE")

        # fmt chunk
        f.write(b"fmt ")
        f.write(struct.pack("<I", 16))  # chunk size
        f.write(struct.pack("<H", 1))   # PCM
        f.write(struct.pack("<H", channels))
        f.write(struct.pack("<I", sample_rate))
        f.write(struct.pack("<I", byte_rate))
        f.write(struct.pack("<H", block_align))
        f.write(struct.pack("<H", bits_per_sample))

        # data chunk
        f.write(b"data")
        f.write(struct.pack("<I", data_size))
        f.write(pcm_data)


# ─────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────

def decode_entry(data: bytes) -> tuple[bytearray, dict]:
    """Decode an OldSound entry to 16-bit PCM + entry metadata."""
    info = parse_oldsound_entry(data)
    fmt = info["formatTag"]
    channels = info["channels"]
    sample_rate = info["sampleRate"]

    if fmt == 1:
        # PCM — pass through (already raw PCM samples)
        pcm = bytearray(info["adpcmData"])
    elif fmt == 2:
        # MS ADPCM — decode
        pcm = decode_ms_adpcm(
            fmt_tag=fmt,
            channels=channels,
            sample_rate=sample_rate,
            bits_per_sample=info["bitsPerSample"],
            samples_per_block=info.get("samplesPerBlock", 512),
            coef1=info.get("coef1", COEFF1_TABLE),
            coef2=info.get("coef2", COEFF2_TABLE),
            adpcm_data=info["adpcmData"],
            total_samples=info.get("chunkSize", 0),
        )
    else:
        raise ValueError(f"Unsupported format tag: {fmt} (only 1=PCM, 2=MS ADPCM)")

    return pcm, info


def handle_single_file(input_path: str, output_path: str | None) -> None:
    with open(input_path, "rb") as f:
        data = f.read()

    pcm, info = decode_entry(data)
    if output_path is None:
        output_path = os.path.splitext(input_path)[0] + ".wav"

    write_wav(output_path, bytes(pcm), info["channels"], info["sampleRate"], 16)
    name = info.get("name", "")
    print(f"Decoded: {input_path} → {output_path}")
    print(f"  Format: {'MS ADPCM' if info['formatTag'] == 2 else 'PCM'}")
    print(f"  Channels: {info['channels']}, SampleRate: {info['sampleRate']} Hz")
    print(f"  Name: {name}")
    print(f"  PCM size: {len(pcm)} bytes")


def handle_bank_file(bank_path: str, out_dir: str | None) -> None:
    """
    Parse a sound bank (sequence of compressed entries).
    Each entry is: s32 decompressedSize (or -1), then tinf-deflated data.
    Since we take already-decompressed data, this treats the bank as a
    raw concatenation of decompressed OldSound entries.
    """
    # For now, handle a single entry; multi-entry bank support would need
    # the compression layer (zlib/tinf).  The user can extract entries
    # separately and pass them to this script.
    handle_single_file(bank_path, out_dir)


def main() -> None:
    import argparse
    p = argparse.ArgumentParser(description='Decode OldSound ADPCM to WAV using Ghidra-derived algorithm.')
    p.add_argument('input', nargs='?', help='Input OldSound ADPCM file')
    p.add_argument('output', nargs='?', help='Output WAV file (default: input name + .wav)')
    args = p.parse_args()

    if not args.input:
        p.print_help()
        sys.exit(1)

    input_path = args.input
    output_path = args.output

    if not os.path.isfile(input_path):
        print(f"Error: file not found — {input_path}", file=sys.stderr)
        sys.exit(1)

    handle_single_file(input_path, output_path)


if __name__ == "__main__":
    main()
