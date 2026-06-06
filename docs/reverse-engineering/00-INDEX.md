# WAR2099 Reverse Engineering Documentation

## Index

| # | Document | Description |
|---|----------|-------------|
| 01 | [executable-overview.md](01-executable-overview.md) | PE structure, game engine detection (Clickteam MMF v2.2.98) |
| 02 | [overlay-structure.md](02-overlay-structure.md) | Appended data format, 7 embedded DLLs, directory entries |
| 03 | [application-data-format.md](03-application-data-format.md) | "PAME" header, chunk format, 622 record manifest |
| 04 | [decompression-algorithm.md](04-decompression-algorithm.md) | LZSS+Huffman: modes 5, 6, 7 |
| 05 | [resource-extraction.md](05-resource-extraction.md) | Complete catalog: 355 objects, 1298 strings, 20 frames |
| 06 | [full-decompressor-implementation.md](06-full-decompressor-implementation.md) | Working Python decompressor, extraction results |
| 07 | [sprites-hunt-end.md](07-sprites-hunt-end.md) | Sprite RLE decoder hunt — suspended for future work |
| 08 | [midi-extraction.md](08-midi-extraction.md) | ✅ All 14 MIDI files extracted, bank format documented |
| 09 | [cncs232-analysis.md](09-cncs232-analysis.md) | CNCS232.dll runtime library: sprite rendering, audio, serialization |
