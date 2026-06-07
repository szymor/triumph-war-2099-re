#!/usr/bin/env python3
"""
Comprehensive resource extractor for Clickteam Fusion EXEs (MMF 1.5 format).
Extracts: images, sounds, music, frames, metadata.
"""
import struct, subprocess, os, zlib, argparse, sys
from PIL import Image

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TINF = os.path.join(SCRIPT_DIR, "tinf", "tinf_decompress")

def R16(d, o): return struct.unpack_from('<H', d, o)[0]
def R32(d, o): return struct.unpack_from('<I', d, o)[0]

def tinf_decompress(data):
    """Decompress using tinf via pipe, returns (decompressed_data, consumed_bytes)."""
    r = subprocess.run([TINF], input=data, capture_output=True, timeout=30)
    if r.returncode != 0 or len(r.stdout) < 8:
        return None, 0
    consumed = R32(r.stdout, 0)
    actual = R32(r.stdout, 4)
    return r.stdout[8:8 + actual], consumed

def zlib_decompress(data):
    try: return zlib.decompress(data, -zlib.MAX_WBITS), None
    except:
        try: return zlib.decompress(data), None
        except: return None, None

def parse_image_bank(data, out_dir):
    img_dir = os.path.join(out_dir, 'images')
    os.makedirs(img_dir, exist_ok=True)
    r = 0
    count = R32(data, r); r += 4
    print(f"  Image Bank: {count} entries")
    extracted = 0
    for i in range(count):
        if r + 4 > len(data): break
        handle = R32(data, r)
        decomp, consumed = tinf_decompress(data[r+4:])
        if decomp is None or len(decomp) < 24: break
        if not (0 < R16(decomp, 10) < 5000 and 0 < R16(decomp, 12) < 5000): break
        data_size = R32(decomp, 6)
        w, h = R16(decomp, 10), R16(decomp, 12)
        mode = decomp[14]
        entry_size = 8 + consumed
        pixel_data = decomp[24:24+data_size]
        if mode == 6 and len(pixel_data) >= w * h * 2:
            print(f"    Image {i}: handle={handle:6d} w={w:4d} h={h:4d} mode={mode:3d} data={data_size:7d} entry={entry_size:6d}")
            rgb = bytearray()
            for py in range(h):
                for px in range(w):
                    off = (py * w + px) * 2
                    if off + 2 <= len(pixel_data):
                        p = R16(pixel_data, off)
                        rgb.extend([((p>>10)&0x1F)*255//31, ((p>>5)&0x1F)*255//31, (p&0x1F)*255//31])
            img = Image.new('RGB', (w, h))
            img.putdata([(rgb[i], rgb[i+1], rgb[i+2]) for i in range(0, w*h*3, 3)])
            img.save(os.path.join(img_dir, f'img_{handle}_{w}x{h}.png'))
            extracted += 1
        r += entry_size
    print(f"\n    Extracted {extracted} images")

def parse_music_bank(data, out_dir):
    music_dir = os.path.join(out_dir, 'music')
    os.makedirs(music_dir, exist_ok=True)
    r = 0
    count = R32(data, r); r += 4
    print(f"  Music Bank: {count} entries")
    extracted = 0
    for i in range(count):
        if r + 12 > len(data): break
        handle = R32(data, r); r += 4
        decomp_size = R32(data, r); r += 4
        comp_size = R32(data, r); r += 4
        if comp_size <= 0 or r + comp_size > len(data): break
        dec, _ = zlib_decompress(data[r:r+comp_size])
        r += comp_size
        if dec is None or len(dec) < 24: continue
        name_len = R32(dec, 20)
        if 0 < name_len < 500:
            try:
                name = dec[24:24+name_len*2].decode('utf-16-le', errors='replace').strip('\x00').strip()
            except:
                name = f'entry_{handle}'
            data_start = 24 + name_len * 2
            raw_data = dec[data_start:]
            ext = '.bin'
            if raw_data[:4] == b'RIFF': ext = '.wav'
            elif raw_data[:4] == b'OggS': ext = '.ogg'
            fname = ''.join(c for c in f'music_{handle}_{name}{ext}' if c.isalnum() or c in '._- ')
            with open(os.path.join(music_dir, fname), 'wb') as f:
                f.write(raw_data)
            extracted += 1
    with open(os.path.join(music_dir, 'music_bank_raw.bin'), 'wb') as f:
        f.write(data)
    print(f"    Extracted {extracted} music files")

def main():
    parser = argparse.ArgumentParser(description='Extract images, sounds, music, frames from CCN data.')
    parser.add_argument('--ccn', default='resources/ccn_data.bin', help='Input CCN data file')
    parser.add_argument('--out', default='resources/extracted', help='Output directory')
    args = parser.parse_args()
    OUT_DIR = args.out
    os.makedirs(OUT_DIR, exist_ok=True)

    if not os.path.isfile(TINF):
        print(f"ERROR: {TINF} not found. Run: bash scripts/build_tinf.sh", file=sys.stderr)
        return

    print("=== Extracting Resources from 2099_23.exe ===\n")
    with open(args.ccn, 'rb') as f:
        ccn = f.read()

    runtime_ver = R16(ccn, 4)
    prod_build = R32(ccn, 12)
    print(f"Format: {ccn[0:4].decode()}, Runtime: {runtime_ver}, Build: {prod_build}")

    pos = 16
    chunks = {}
    while pos < len(ccn):
        cid = R16(ccn, pos)
        cflag = R16(ccn, pos+2)
        csize = R32(ccn, pos+4)
        if cid == 32639 or csize > 10000000 or csize <= 0: break
        raw = ccn[pos+8:pos+8+csize]
        decomp = tinf_decompress(raw)[0] if cflag == 1 else raw
        chunks.setdefault(cid, []).append(decomp)
        pos += 8 + csize

    print(f"\nParsed {sum(len(v) for v in chunks.values())} chunks")

    meta = {}
    for cid, attr in [(8740, 'Name'), (8741, 'Author'), (8763, 'Copyright')]:
        if cid in chunks and chunks[cid][0]:
            v = chunks[cid][0].rstrip(b'\x00').decode('ascii', errors='replace')
            meta[attr] = v
    print(f"\nGame: {meta.get('Name', 'Unknown')}")
    print(f"Author: {meta.get('Author', 'Unknown')}")
    with open(os.path.join(OUT_DIR, 'metadata.txt'), 'w') as f:
        for k, v in meta.items(): f.write(f"{k}: {v}\n")

    if 26214 in chunks:
        print("\n=== Image Bank ===")
        parse_image_bank(chunks[26214][0], OUT_DIR)
    if 26217 in chunks:
        print("\n=== Music Bank ===")
        parse_music_bank(chunks[26217][0], OUT_DIR)

    for cid, name in [(26216, 'sound_bank'), (26215, 'font_bank'), (8760, 'binary_files'), (8755, 'global_strings')]:
        if cid in chunks:
            d = os.path.join(OUT_DIR, name.split('_')[0] + 's' if '_' in name else name)
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, f'{name}.bin'), 'wb') as f:
                f.write(chunks[cid][0])

    if 13107 in chunks:
        frame_dir = os.path.join(OUT_DIR, 'frames')
        os.makedirs(frame_dir, exist_ok=True)
        for i, fd in enumerate(chunks[13107]):
            with open(os.path.join(frame_dir, f'frame_{i:03d}.bin'), 'wb') as f:
                f.write(fd)

    img_count = len([f for f in os.listdir(os.path.join(OUT_DIR, 'images')) if f.endswith('.png')]) if os.path.exists(os.path.join(OUT_DIR, 'images')) else 0
    music_count = len([f for f in os.listdir(os.path.join(OUT_DIR, 'music')) if not f.endswith('.bin')]) if os.path.exists(os.path.join(OUT_DIR, 'music')) else 0
    print(f"\n=== Summary ===")
    print(f"  Game:     {meta.get('Name', 'Unknown')}")
    print(f"  Author:   {meta.get('Author', 'Unknown')}")
    print(f"  Images:   {img_count}")
    print(f"  Music:    {music_count}")
    print(f"  Frames:   {len(chunks.get(13107, []))}")
    # Extract sounds
    sys.path.insert(0, SCRIPT_DIR)
    from extract_sounds import extract_sounds as es
    sounds_out = os.path.join(OUT_DIR, "sounds")
    print(f"\n=== Extracting Sounds ===")
    with open(args.ccn, "rb") as f:
        es(f.read(), sounds_out)

    print(f"\nAll resources in {OUT_DIR}/")

if __name__ == '__main__':
    main()
