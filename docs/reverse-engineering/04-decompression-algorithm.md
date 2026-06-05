# 4. Decompression Algorithm

## Overview

The MMF/Click & Create runtime uses a custom **LZSS + Huffman** decompression algorithm for embedded media chunks. Implemented in `FUN_00410470` of the CNCRT32 runtime.

## Bit Stream

A bit-oriented reader that reads bytes from the compressed data stream into a 32-bit buffer:

```
Function: FUN_0040f850 (buffer refill)
Reads from file into 32KB input buffer
Maintains: bit buffer, bits available counter
```

Reading n bits:
```
1. Refill buffer until at least n bits available
2. Extract n bits from buffer (buffer & ((1 << n) - 1))
3. Shift buffer right by n bits
```

## Main Loop (FUN_00410470)

```
while continuation_flag:
    mode = read_bits(4)
    continuation_flag = (mode & 8) >> 3
    mode = mode & 7
    
    switch mode:
        5: mode5_huffman_lzss()
        6: mode6_dynamic_huffman()
        7: mode7_raw_copy()
        else: skip (return error 2)
```

The 4-bit mode value:
- **Bit 3** (0x8): Continuation flag — if 0, loop ends after this block
- **Bits 0-2**: Mode selector (5, 6, 7)

## Mode 7: Raw Byte Copy (FUN_00410e40)

Simplest mode — copies raw bytes from the compressed stream:

```
count = read_bits(16)
for i in range(count):
    output.append(read_bits(8))
```

## Mode 5: Huffman + LZSS (FUN_00410d00)

Uses pre-defined Huffman trees:

### Huffman Tree Initialization

Two Huffman trees are built once:

| Tree | Symbols | Bit Lengths |
|------|---------|-------------|
| Literal/Length | 29 | [3,3,3,3,3,3,3,3,3, 4,4,4,4, 5,5,5,5, 6,6,6,6, 7,7,7,7, 8,8,8, 9,9] |
| Distance | 30 | Starting from bit length 5 |

### LZSS Decoder (FUN_0040ff40)

Decodes a stream of tokens using Huffman trees:

**Literal byte (value 0x10):**
```
byte = huffman_decode(literal_tree)
output.append(byte)
```

**End marker (value 0x0F):**
```
return DONE
```

**Match (other values):**
```
length_code = huffman_decode(literal_tree)
extra_len_bits = read_bits(extra_bits[length_code])
match_length = length_base[length_code] + extra_len_bits

distance_code = huffman_decode(distance_tree)
extra_dist_bits = read_bits(extra_bits[distance_code])
match_distance = dist_base[distance_code] + extra_dist_bits

// Copy match_distance bytes from match_distance bytes ago
output.copy_from_window(match_distance, match_length)
```

### Sliding Window

A 32KB (0x8000) circular buffer serves as the LZ77 dictionary. When full, 8KB (0x2000) is flushed to output.

### Lookup Tables

Pre-computed tables from the runtime:

| Table | Entries | Purpose |
|-------|---------|---------|
| BIT_LEN_MASK | 32 | Mask `(2^n - 1)` for each bit length |
| EXTRA_BITS | 30 | Extra bits for length/distance codes |
| LENGTH_BASE | 29 | Base match lengths |
| DIST_BASE | 28 | Base match distances |

## Mode 6: Dynamic Huffman (FUN_00410700)

Same as Mode 5 but reads Huffman tree descriptions from the compressed stream:

1. Read literal/length tree size (5 bits, range 0x101-0x11E)
2. Read distance tree size (5 bits, range 1-0x1E)  
3. Read bit lengths for each code using run-length encoding
4. Build trees using FUN_0040fa50
5. Decompress using FUN_0040ff40

## Huffman Tree Builder (FUN_0040fa50)

Standard canonical Huffman tree builder:

1. Count frequency of each bit length
2. Find min/max bit lengths used
3. Compute starting code for each bit length
4. Assign codes to symbols in order
5. Build multi-level lookup table for fast decoding

The tree is stored as a table of 6-byte entries:
```
[code:1][bit_length:1][value:2][next_table_offset:2]
```
