#!/usr/bin/env python3
"""
Extract and decode all sounds from 2099_23.exe into WAV files.

Reads the CCN data, finds the sound bank (chunk 26216), decompresses
each entry with tinf, then decodes MS ADPCM to 16-bit PCM.

Usage:
  python scripts/extract_sounds.py [--ccn resources/ccn_data.bin] [--out resources/extracted/sounds/]

Requires: scripts/tinf/tinf_decompress (build with scripts/build_tinf.sh)
"""
from __future__ import annotations
import struct, subprocess, os, sys, argparse

# ─────────────────────────────────────────────────────────────────────
# MS ADPCM tables (from Ghidra: 0x43b208, 0x43b228, 0x43b238)
# ─────────────────────────────────────────────────────────────────────
ADAPT = [230, 230, 230, 230, 307, 409, 512, 614,
         768, 614, 512, 409, 307, 230, 230, 230]
COEF1 = [256, 512, 0, 192, 240, 460, 392]
COEF2 = [0, -256, 0, 64, 0, -208, -232]

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TINF_TOOL = os.path.join(SCRIPT_DIR, "tinf", "tinf_decompress")

# ─────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────
def u16(d, o): return struct.unpack_from("<H", d, o)[0]
def u32(d, o): return struct.unpack_from("<I", d, o)[0]
def s16(d, o): return struct.unpack_from("<h", d, o)[0]
def clamp(x): return max(-32768, min(32767, x))

# ─────────────────────────────────────────────────────────────────────
# tinf decompression wrapper
# ─────────────────────────────────────────────────────────────────────
def tinf_decompress(data: bytes) -> tuple[bytes | None, int]:
    """Decompress old-format deflate data via pipe to the C tinf tool.
    
    Input: [decomp_size(u32)][deflate_data...]
    Returns: (decompressed_bytes, consumed_from_data) or (None, 0) on failure.
    consumed_from_data = 4 (decomp_size) + deflate_bytes_consumed
    """
    r = subprocess.run([TINF_TOOL], input=data, capture_output=True, timeout=30)
    if r.returncode != 0 or len(r.stdout) < 8:
        return None, 0
    consumed_deflate = u32(r.stdout, 0)
    actual = u32(r.stdout, 4)
    return r.stdout[8:8 + actual], 4 + consumed_deflate

# ─────────────────────────────────────────────────────────────────────
# MS ADPCM decoder (faithful to decode_ms_adpcm @ 0x00409c50)
# ─────────────────────────────────────────────────────────────────────
def decode_ms_adpcm(
    adpcm_data: bytes,
    channels: int,
    samples_per_block: int,
    coef1: list[int],
    coef2: list[int],
) -> bytearray:
    """Decode MS ADPCM blocks → 16-bit PCM bytearray."""
    out = bytearray()
    block_header_size = channels * 7  # pred*ch + delta*2*ch + s1*2*ch + s2*2*ch
    off = 0

    while off + block_header_size <= len(adpcm_data):
        # ── Block header: grouped by type, not per-channel ──
        if off + channels > len(adpcm_data):
            break
        ch_pred = list(adpcm_data[off:off + channels])
        off += channels
        if any(p >= 7 for p in ch_pred):
            break  # invalid predictor, stop

        if off + channels * 6 > len(adpcm_data):
            break
        ch_delta = [s16(adpcm_data, off + i * 2) for i in range(channels)]
        off += channels * 2
        ch_s1 = [s16(adpcm_data, off + i * 2) for i in range(channels)]
        off += channels * 2
        ch_s2 = [s16(adpcm_data, off + i * 2) for i in range(channels)]
        off += channels * 2

        # Local coefficients for this block
        local_c1 = [coef1[p] for p in ch_pred]
        local_c2 = [coef2[p] for p in ch_pred]

        # Output initial samples (sample2 first, then sample1)
        for ch in range(channels):
            out += struct.pack("<h", ch_s2[ch])
        for ch in range(channels):
            out += struct.pack("<h", ch_s1[ch])

        samples_written = 2
        need_new_byte = True
        lo_val = 0
        next_nib = 0

        while samples_written < samples_per_block:
            for ch in range(channels):
                if need_new_byte:
                    if off >= len(adpcm_data):
                        return out
                    byte_val = adpcm_data[off]
                    off += 1
                    up = (byte_val >> 4) & 0xF
                    nib_signed = (up - 16) if (up & 8) else up
                    lo_val = byte_val & 0xF
                    nib_val = up
                    next_nib = (lo_val - 16) if (lo_val & 8) else lo_val
                    need_new_byte = False
                else:
                    nib_signed = next_nib
                    nib_val = lo_val
                    need_new_byte = True

                # Adaptation
                orig_delta = ch_delta[ch]
                new_delta = (ADAPT[nib_val & 0xF] * orig_delta) >> 8
                if new_delta < 16:
                    new_delta = 16
                ch_delta[ch] = new_delta

                # Prediction
                c1 = local_c1[ch]
                c2 = local_c2[ch]
                pred = (c1 * ch_s1[ch] + c2 * ch_s2[ch]) >> 8
                sample = clamp(pred + nib_signed * orig_delta)

                out += struct.pack("<h", sample)
                ch_s2[ch] = ch_s1[ch]
                ch_s1[ch] = sample
            samples_written += 1

    return out


# ─────────────────────────────────────────────────────────────────────
# OldSound entry parser + decoder
# ─────────────────────────────────────────────────────────────────────
def decode_oldsound_entry(data: bytes) -> tuple[bytearray, dict]:
    """Parse and decode a decompressed OldSound entry.
    
    Returns: (pcm_bytes, info_dict)
    """
    off = 0
    info = {}
    info["checksum"] = u16(data, off); off += 2
    info["references"] = u32(data, off); off += 4
    info["size"] = u32(data, off); off += 4
    info["flags"] = u32(data, off); off += 4
    info["reserved"] = u32(data, off); off += 4
    name_len = struct.unpack_from("<i", data, off)[0]; off += 4

    if name_len < 0 or name_len > 4096:
        raise ValueError(f"Invalid nameLen: {name_len}")

    info["name"] = data[off:off + name_len].rstrip(b"\x00").decode("latin-1", errors="replace")
    off += name_len

    waveform_off = off
    fmt_tag = u16(data, off); off += 2
    channels = u16(data, off); off += 2
    sample_rate = u32(data, off); off += 4
    byte_rate = u32(data, off); off += 4
    block_align = u16(data, off); off += 2
    bits_per_sample = u16(data, off); off += 2
    cb_size = u16(data, off); off += 2

    info["formatTag"] = fmt_tag
    info["channels"] = channels
    info["sampleRate"] = sample_rate
    info["byteRate"] = byte_rate
    info["blockAlign"] = block_align
    info["bitsPerSample"] = bits_per_sample

    if fmt_tag == 2:  # MS ADPCM
        samples_per_block = u16(data, off); off += 2
        num_predictors = data[off]; off += 2
        info["samplesPerBlock"] = samples_per_block
        info["numPredictors"] = num_predictors

        coef1_list, coef2_list = [], []
        for _ in range(num_predictors):
            coef1_list.append(s16(data, off)); off += 2
            coef2_list.append(s16(data, off)); off += 2
        info["coef1"] = coef1_list
        info["coef2"] = coef2_list
    else:
        raise ValueError(f"Unsupported format tag: {fmt_tag}")

    # ADPCM data offset = waveform_off + cb_size + 0x16
    adpcm_off = waveform_off + cb_size + 0x16
    adpcm_data = data[adpcm_off:]

    pcm = decode_ms_adpcm(
        adpcm_data, channels, samples_per_block,
        coef1_list, coef2_list,
    )
    return pcm, info


# ─────────────────────────────────────────────────────────────────────
# WAV writer
# ─────────────────────────────────────────────────────────────────────
def write_wav(path: str, pcm: bytes, channels: int, sample_rate: int) -> None:
    w = bytearray()
    w.extend(b"RIFF")
    w.extend(struct.pack("<I", 36 + len(pcm)))
    w.extend(b"WAVE")
    w.extend(b"fmt ")
    w.extend(struct.pack("<I", 16))
    w.extend(struct.pack("<HHIIHH", 1, channels, sample_rate,
                         sample_rate * channels * 2, channels * 2, 16))
    w.extend(b"data")
    w.extend(struct.pack("<I", len(pcm)))
    w.extend(pcm)
    with open(path, "wb") as f:
        f.write(bytes(w))


# ─────────────────────────────────────────────────────────────────────
# Sound bank parser
# ─────────────────────────────────────────────────────────────────────
def extract_sounds(ccn_data: bytes, out_dir: str) -> int:
    """Extract and decode all sounds from the CCN data.
    
    Returns: number of successfully decoded entries.
    """
    # Find the sound bank chunk (id=26216 = 0x6668)
    pos = 16
    snd_data = None
    while pos < len(ccn_data):
        cid = u16(ccn_data, pos)
        csize = u32(ccn_data, pos + 4)
        if cid == 32639:
            break
        if cid == 26216:
            snd_data = ccn_data[pos + 8:pos + 8 + csize]
            break
        pos += 8 + csize
        if csize > 10_000_000 or csize <= 0:
            break

    if snd_data is None:
        print("ERROR: Sound bank chunk (id=26216) not found", file=sys.stderr)
        return 0

    count = u32(snd_data, 0)
    print(f"Sound bank: {len(snd_data)} bytes, {count} entries")

    rr = 4
    success = 0
    os.makedirs(out_dir, exist_ok=True)

    for i in range(count):
        if rr + 4 > len(snd_data):
            break
        handle = u32(snd_data, rr)
        rr += 4

        compressed = snd_data[rr:]
        dec, consumed = tinf_decompress(compressed)
        if dec is None:
            print(f"  [{i:2d}] FAILED decompress")
            break

        try:
            pcm, info = decode_oldsound_entry(dec)
        except (ValueError, struct.error) as e:
            print(f"  [{i:2d}] DECODE ERROR: {e}")
            break

        name_safe = "".join(c for c in info["name"] if c.isalnum() or c in "._- ")
        fname = f"{out_dir}/sound_{handle:02d}_{name_safe}.wav"
        write_wav(fname, bytes(pcm), info["channels"], info["sampleRate"])

        print(f"  [{i:2d}] h={handle:2d} {info['name']:20s} "
              f"ch={info['channels']} sr={info['sampleRate']}Hz "
              f"{len(pcm)//info['channels']//2//info['sampleRate']:.2f}s")

        success += 1
        rr += consumed  # advance past this entry (decomp_size + deflate)

    return success


# ─────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────
def main() -> None:
    parser = argparse.ArgumentParser(description="Extract sounds from 2099_23.exe resources")
    parser.add_argument("--ccn", default="resources/ccn_data.bin",
                        help="Path to extracted CCN data file")
    parser.add_argument("--out", default="resources/extracted/sounds",
                        help="Output directory for WAV files")
    args = parser.parse_args()

    if not os.path.isfile(TINF_TOOL):
        print(f"ERROR: {TINF_TOOL} not found. Build it first:", file=sys.stderr)
        print(f"  bash scripts/build_tinf.sh", file=sys.stderr)
        sys.exit(1)

    if not os.path.isfile(args.ccn):
        print(f"ERROR: {args.ccn} not found", file=sys.stderr)
        sys.exit(1)

    with open(args.ccn, "rb") as f:
        ccn_data = f.read()

    print(f"CCN data: {len(ccn_data)} bytes")
    print(f"Magic: {ccn_data[:4].decode('ascii', errors='replace')}")

    n = extract_sounds(ccn_data, args.out)
    print(f"\nSuccessfully extracted {n} sounds to {args.out}/")


if __name__ == "__main__":
    main()
