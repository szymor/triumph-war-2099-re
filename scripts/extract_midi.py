#!/usr/bin/env python3
"""
Extract all MIDI files from the Music Bank (chunk 0x6669) in 2099_23.exe.

The music bank is stored inside the CCN data of the Clickteam Fusion 1.5 game.
Each entry is a tinf-compressed (old-format deflate) block containing:

  Raw bank format (music_bank_raw.bin):
    [count: u32 LE]
    [entries...]

  Each entry (after the count):
    [handle: u32 LE]            — identifier for the game engine
    [deflate_data...]           — tinf-compressed (old deflate)

  Decompressed MusicFile format (MMF 1.5):
    +0x00  checksum    (u32 LE)
    +0x04  references  (u32 LE)
    +0x08  data_size   (u32 LE)  — size of name + MIDI data
    +0x0C  flags       (u32 LE)
    +0x10  reserved    (u16 LE)
    +0x12  name_len    (u16 LE)  — length of track name in bytes
    +0x14  name        (ASCII, name_len bytes, null-padded to even)
    +0x14+name_len     MIDI data (starts with MThd)

Usage:
  python scripts/extract_midi.py [--ccn resources/ccn_data.bin] [--out resources/extracted/music/]
"""
from __future__ import annotations
import struct, subprocess, os, sys, argparse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TINF_TOOL = os.path.join(SCRIPT_DIR, "tinf", "tinf_decompress")


# ─────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────
def u32(d, o): return struct.unpack_from("<I", d, o)[0]


def tinf_decompress(data: bytes) -> tuple[bytes | None, int]:
    """Decompress old-format deflate via the C tinf tool.
    
    Input:  [decomp_size: u32 LE][deflate data...]
    Output: [consumed: u32 LE][actual: u32 LE][decompressed data...]
    Returns (decompressed_bytes, bytes_consumed_from_input) or (None, 0).
    """
    r = subprocess.run([TINF_TOOL], input=data, capture_output=True, timeout=30)
    if r.returncode != 0 or len(r.stdout) < 8:
        return None, 0
    consumed = u32(r.stdout, 0)
    actual = u32(r.stdout, 4)
    return r.stdout[8:8 + actual], consumed


def parse_music_header(dec: bytes) -> dict:
    """Parse the MMF 1.5 MusicFile header from decompressed data."""
    info = {}
    if len(dec) < 20:
        return info
    
    info["checksum"] = u32(dec, 0)
    info["references"] = u32(dec, 4)
    info["data_size"] = u32(dec, 8)
    info["flags"] = u32(dec, 12)
    info["reserved"] = struct.unpack_from("<H", dec, 16)[0]
    name_len = struct.unpack_from("<H", dec, 18)[0]
    info["name_len"] = name_len
    
    if 0 < name_len < 200 and 20 + name_len <= len(dec):
        name = dec[20:20 + name_len].decode("latin-1", errors="replace").strip("\x00")
        if name:
            info["name"] = name
    
    return info


def extract_midi_from_decompressed(dec: bytes) -> tuple[bytes | None, dict]:
    """Extract MIDI data from a decompressed MusicFile entry.
    
    Returns (midi_bytes, info_dict) or (None, info_dict).
    """
    info = parse_music_header(dec)
    name = info.get("name", "")
    name_len = info.get("name_len", 0)
    
    # MIDI starts after the header + name
    midi_offset = 20 + name_len
    # Align to even (name is padded with null bytes)
    if midi_offset % 2 != 0:
        midi_offset += 1
    
    if midi_offset + 4 > len(dec):
        # Try fallback: scan for MThd
        mthd = dec.find(b"MThd")
        if mthd >= 0:
            midi_offset = mthd
        else:
            # Try FUN_0040a220 header format
            if len(dec) >= 0x16:
                hdr_sz = u32(dec, 0x12)
                fmt_offset = 0x16 + hdr_sz
                if fmt_offset + 4 <= len(dec) and dec[fmt_offset:fmt_offset+4] == b"MThd":
                    midi_offset = fmt_offset
                else:
                    return None, info
            else:
                return None, info
    
    midi_data = dec[midi_offset:]
    if midi_data[:4] != b"MThd":
        # Scan for MThd as fallback
        mthd = midi_data.find(b"MThd")
        if mthd >= 0:
            midi_data = midi_data[mthd:]
        else:
            return None, info
    
    fmt = struct.unpack_from(">H", midi_data, 8)[0]
    tracks = struct.unpack_from(">H", midi_data, 10)[0]
    
    info["midi_format"] = fmt
    info["midi_tracks"] = tracks
    info["midi_size"] = len(midi_data)
    
    return midi_data, info


# ─────────────────────────────────────────────────────────────────────
# Main extraction
# ─────────────────────────────────────────────────────────────────────
def extract_midi(ccn_data: bytes, out_dir: str) -> int:
    """Extract all MIDI files from the CCN music bank.
    
    Returns number of MIDI files extracted.
    """
    # Find the music bank chunk (0x6669 = 26217)
    pos = 16
    bank_data = None
    while pos < len(ccn_data):
        cid = u32(ccn_data, pos) & 0xFFFF  # low 16 bits
        csize = u32(ccn_data, pos + 4)
        if cid == 32639 or csize > 10_000_000 or csize <= 0:
            break
        if cid == 26217:  # 0x6669
            bank_data = ccn_data[pos + 8:pos + 8 + csize]
            print(f"Music bank: {csize} bytes at CCN offset 0x{pos+8:x}")
            break
        pos += 8 + csize
    
    if bank_data is None:
        print("ERROR: Music bank chunk (0x6669) not found", file=sys.stderr)
        return 0
    
    count = u32(bank_data, 0)
    print(f"Entries: {count}")
    
    os.makedirs(out_dir, exist_ok=True)
    success = 0
    
    r = 4  # start after count
    for entry_idx in range(count):
        if r + 4 > len(bank_data):
            break
        
        handle = u32(bank_data, r)
        
        # Try tinf decompression starting at r+4
        dec, consumed = tinf_decompress(bank_data[r + 4:])
        extra_header = 4  # handle field
        
        if not dec:
            # Maybe there's an extra 4-byte field before the deflate block
            dec, consumed = tinf_decompress(bank_data[r + 8:])
            extra_header = 8
        
        if not dec:
            print(f"  [{entry_idx:2d}] FAILED at offset 0x{r:x} (handle=0x{handle:08X})")
            r += 1  # try next alignment
            continue
        
        midi_data, info = extract_midi_from_decompressed(dec)
        
        name = info.get("name", "unknown")
        fmt = info.get("midi_format", 0)
        tracks = info.get("midi_tracks", 0)
        
        if midi_data:
            safe_name = "".join(c for c in name if c.isalnum() or c in "._- ") or "unknown"
            fname = f"{out_dir}/{entry_idx:02d}_{safe_name}_fmt{fmt}_trk{tracks}.mid"
            with open(fname, "wb") as f:
                f.write(midi_data)
            
            print(f"  [{entry_idx:2d}] handle=0x{handle:08X} name='{name}' "
                  f"MIDI fmt={fmt} trk={tracks} ({info['midi_size']}B) -> {os.path.basename(fname)}")
            success += 1
        else:
            print(f"  [{entry_idx:2d}] handle=0x{handle:08X} name='{name}' "
                  f"decomp={len(dec)}B — no MIDI data found")
            # Save the decompressed raw data for investigation
            raw_fname = f"{out_dir}/{entry_idx:02d}_{safe_name}_raw.bin"
            with open(raw_fname, "wb") as f:
                f.write(dec)
            print(f"    Saved raw decompressed to {raw_fname}")
        
        r += extra_header + consumed
    
    return success


# ─────────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────────
def main() -> None:
    parser = argparse.ArgumentParser(
        description="Extract MIDI files from 2099_23.exe game resources"
    )
    parser.add_argument(
        "--ccn", default="resources/ccn_data.bin",
        help="Path to the extracted CCN data file"
    )
    parser.add_argument(
        "--out", default="resources/extracted/music",
        help="Output directory for MIDI files"
    )
    args = parser.parse_args()

    if not os.path.isfile(TINF_TOOL):
        print(f"ERROR: {TINF_TOOL} not found. Build it first:")
        print(f"  bash scripts/build_tinf.sh")
        sys.exit(1)

    if not os.path.isfile(args.ccn):
        print(f"ERROR: {args.ccn} not found")
        sys.exit(1)

    with open(args.ccn, "rb") as f:
        ccn_data = f.read()

    print(f"CCN data: {len(ccn_data)} bytes")
    n = extract_midi(ccn_data, args.out)
    print(f"\nExtracted {n} MIDI files to {args.out}/")


if __name__ == "__main__":
    main()
