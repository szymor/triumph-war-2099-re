# 3. Application Data Format

## Header

The application data begins with a 16-byte header:

```
Offset  Size  Value       Description
──────  ────  ─────       ───────────
+0      4     0x454D4150  Magic: "PAME" (little-endian)
+4      4     0x00000300  Version/signature (checked by runtime)
+8      8     0x...       Remaining header data
```

After the header, control chunks are read:

```
Offset  Size  Value                   Description
──────  ────  ─────                   ───────────
+0x10   8     [0x2223][0x0001][69]    Control chunk (compressed, 69→84 bytes)
+0x61   19    Raw data                Initialization data
+0x7C   ?     Raw game content        Main game data begins
```

## Record Structure

The main game data uses a record-based format. Each record is delimited by:

```
7F 7F 00 00 00 00 00 00 44 44
```

### Record Fields

```
Offset  Size  Description
──────  ────  ───────────
+0      2     Record tag (0x7F7F)
+2      8     Padding/field data
+10     2     Sub-tag (0x4444)
+12     8     Type/identifier bytes
+20     ?     Binary property data
?       ?     String field: ED [flags] [strlen] [name\0] FD ...
```

### String Field Format

Two variants found:

**Format A** (flags = 0x0000):
```
ED 00 00 SS SS SS SS [string\0] FD ...
```
Where `SS SS SS SS` = 32-bit string length (little-endian)

**Format B** (flags = 0x01XX):
```
ED 01 XX LL LL LL LL SS SS SS SS FF FF FF [string\0] FD ...
```
Where:
- `LL LL LL LL` = first length field
- `SS SS SS SS` = string length
- `FF FF FF` = flags before string

## Record Hierarchy

The 355 named records are organized hierarchically:

1. **Application-level records** (first ~30)
   - Counter, Active, DIFFICULTY VALUES, MAX CHARACTER LIMIT, START, options
   - Application name (DARKSUNGAMES), EXIT, secret

2. **Menu/settings records**
   - difficulty, craze, players, main game 2/3, settings

3. **Object definitions** (~200 records)
   - Player objects: P1, P2, P3, P4 (sprites, spawn points)
   - Weapons: Plasma Ball, Grenade, Flame, bullet, cannon
   - Enemies: Troop, Commander 1-4, Tank, ground bot, alien spawner
   - Environment: Door 1-15, Breakable wall, glass, computer area

4. **Level/Frame references** (~20 frames)
   - Title, Debug Frame, Inside 1st level, LAST LEVEL
   - Multiple frame markers at offsets 0x12C3A, 0x1306E, etc.

5. **Per-level object instances** (repeating groups)
   - Each level has its own set of Score 1-4, spawn points, objects
   - Objects are placed using coordinates stored in binary properties
