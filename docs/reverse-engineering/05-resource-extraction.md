# 5. Resource Extraction Results

## Files Extracted

### Game Directory Files (copied)

| File | Size | Description |
|------|------|-------------|
| `cncs232.dll` | 276 KB | Serial/network communication DLL |
| `granade.bmp` | 122 KB | Grenade sprite (202×206×24bit) |
| `smallship.bmp` | 266 KB | Player ship sprite (382×237×24bit) |
| `ddraw.ini` | 12 KB | cnc-ddraw compatibility wrapper config |
| `CNCbars.cfg` | 25 KB | MMF toolbar configuration |
| `CNCmenu.cfg` | 5 KB | MMF menu configuration |
| `CNCsbar.cfg` | 1 KB | MMF scrollbar configuration |

### Embedded Extension DLLs (extracted from overlay)

| File | Size | Purpose |
|------|------|---------|
| `KCCLOCK.dll` | 47 KB | Clock/Timer object |
| `KCDIRECT.dll` | 63 KB | Direction Calculator (by Philip Williams) |
| `KCMIXER.dll` | 20 KB | Sound Mixer object |
| `KCINI.dll` | 21 KB | INI file I/O object |
| `KCPICA.dll` | 112 KB | Picture/Image object |
| `CCTRANS.dll` | 72 KB | Transition effects |
| `SFTRANS.dll` | 111 KB | Screen transitions |

### Application Data

| File | Size | Description |
|------|------|-------------|
| `correct_app_data.bin` | 3,869 KB | Complete game data (PAME header + content) |
| `manifest.json` | - | JSON summary of all records |
| `all_strings.txt` | 21 KB | All 1,298 extracted strings |

## Game Objects (355 named records)

### Player-Related
- `Active`, `Active 2/3/4` — Player sprites
- `smallship` — Player ship
- `granade` — Grenade sprite
- `P1/P2/P3/P4` — Player identifiers
- `P1A/P2A/P3A/P4A` — Alternative player refs
- `P1/P2/P3/P4 Spawn Point` — Spawn locations
- `player SPAWN shield` — Shield powerup
- `Grenades P1/P2/P3/P4` — Per-player grenade count

### Weapons & Projectiles
- `bullet`, `cannon`, `Plasma Ball`, `Plasma Gun`
- `Alien Spit`, `Flame`, `Flame Gun`
- `Trown Grenade`, `Grenade Explosion`, `Big Explosion`
- `Small explosive canister`, `Large explosive drum`
- `Auto Gun`, `Plasma Gun`, `Flame Gun`

### Enemies
- `Troop`, `Troop Carrier`, `Air Support`
- `Commander1`, `Commander 2/3/4`
- `Tank`, `ground bot`, `Krate Ground Bug`
- `Advanced Krate Bug`, `Evolving Bug`, `Krate attack`
- `alien spawner`, `alien spawner 2`, `alien drop`, `alien jump`
- `alien shadow`, `aliens left to go`, `aliens maxer`
- `slime`, `blaze`, `dead gunner`, `Egg`

### Environment
- `Door 1` through `Door 15`
- `Breakable wall`, `Breakable wall 2`
- `glass`, `glass 3/4/5/6`
- `computer area`, `computer area 2` through `9`
- `chemical`, `Crystal`, `dust`, `locked/open`
- `telepad`, `telepad 2`, `zipline drop`, `zipline creator`
- `tracktor beam`, `SMAC`
- `allarm`, `splat`, `blood`, `smoke`

### UI & Scoring
- `Score`, `Score 2/3/4`, `TOTAL MERITS`
- `Counter`, `Counter 2`, `time`
- `MAX CHARACTER LIMIT`
- `OBJECTIVE 1` through `6`
- `difficulty`, `craze o' meter`, `# o' players`
- `players up/down`, `diff up/down`, `craze up/down`

### Game Flow
- `START`, `EXIT`, `options`, `settings`, `secret`
- `Mission Complete`, `Mission Failed`
- `BLITZ!`, `Question & Answer`
- `Word Bubble P1/P2/P3/P4`
- `Difficulty Values`, `Ground Support`, `Ground Reinforcements`
- `Airial Reinforcements`, `Drop troop`

## Frames (20 total)

Frames include: `Title`, `Debug Frame`, `Inside 1st level`, `LAST LEVEL`, and 16 other frames referenced by frame markers in the data section.

## What Remains Encrypted/Compressed

The large data section (~3.8 MB) after the record manifest contains:
- Sprite animations (frame-by-frame pixel data for Active objects)
- Sound effects and MIDI music references  
- Level geometry and object placement coordinates
- Event/trigger scripts

This data uses the MMF proprietary **LZSS+Huffman** compression (Mode 5/6) with a 32KB sliding window. Decompression requires implementing the Huffman tree builder (`FUN_0040fa50`) and LZSS decoder (`FUN_0040ff40`) as described in [04-decompression-algorithm.md](04-decompression-algorithm.md).
