# The War of Genesis III Part 1 - version 1.04a patch analysis

## Identification

- Archive: `War_of_Genesis_3_patch_v1.04a.rar`
- Archive size: 3,612,013 bytes
- SHA-256: `EF968BFE18F72D0291A5344761905287682611BEE4742C77051F877EAE1B6D80`
- Payload folder: `G3104a`
- Patched engine: `alpha.dll`, 1,269,760 bytes, timestamp 2000-02-15
- Comparison baseline: the untouched files in `G3Part1Disk0\Setup` (version 1.03)

The archive contains no original Softmax readme or detailed changelog. The findings below are a direct byte-level comparison of the official 1.04a payload against the untouched 1.03 data.

## Verified scope

| Area | Existing records changed | New records | Notes |
|---|---:|---:|---|
| Battle definitions | 74 | 2 | `.btl` files |
| Battle dialogue | 57 | 2 | `.dlg` files |
| Character definitions | 44 | 6 | `.chr` files |
| Chapter scripts | 9 | 2 | 9 changed `.cpr`; new `0091.cpr` and `0091.clg` |
| Field/map definitions | 12 | 2 | 10 `.fld` and 2 `.flg` changed; new field 0230 |
| Object/graphic resources | 7 | 0 | Selected `.obs` replacements |
| Ability table | 8 | 0 | `Abi.dat` |
| AI table | 3 | 2 | `AI.dat` grows from 46 to 48 records |
| Attack table | 282 | 1 | `Attack.dat` grows from 407 to 408 records |
| Item table | 47 | 0 | Mostly weapons and their linked combat/description data |
| Job table | 5 | 0 | Job requirements/parameters |
| Game engine | 1 file | 0 | `alpha.dll` replaced |

## Confirmed gameplay changes

- The attack system receives the largest revision: 282 existing attack records change.
- 226 attack records receive a changed explicit hit-rate value. Most previously zero values become 80, 90, or 100; several existing 70/80 values are also revised.
- Other numeric attack parameters also change in smaller groups. This is consistent with contemporary player reports that 1.04a reduces special-move damage, lowers firearm accuracy, and makes some ultimate attacks capable of missing.
- A new attack named `Azidahaka 9-shot` is added (record 407; Korean internal name `아지다하카9연사`).
- Eight abilities change, including the rapid-fire abilities and several Azidahaka/Haka actions.
- Forty-seven item records change, concentrated heavily among swords, guns, and named weapons, matching the attack rebalance.
- Five job records change.
- The patch also adds two battles, six character definitions, one chapter, one field, and two AI records.

## Stability and scenario fixes

The replacement of `alpha.dll`, 74 battle definitions, 57 battle-dialogue blocks, 9 chapter scripts, 12 field records, and 7 object resources demonstrates broad bug and scenario correction. The package itself does not identify each corrected symptom. Later users report substantially fewer crashes on 1.04a, but some skill/3D-acceleration crashes can still occur on modern systems.

## Complete changed-file manifest

### Btls

Changed (131): `0000.btl`, `0006.btl`, `0007.btl`, `0007.dlg`, `0008.btl`, `0009.btl`, `0009.dlg`, `0010.btl`, `0010.dlg`, `0013.btl`, `0013.dlg`, `0014.btl`, `0014.dlg`, `0025.btl`, `0025.dlg`, `0033.btl`, `0035.btl`, `0035.dlg`, `0038.btl`, `0040.btl`, `0040.dlg`, `0048.btl`, `0048.dlg`, `0050.btl`, `0050.dlg`, `0053.btl`, `0056.btl`, `0057.btl`, `0058.btl`, `0058.dlg`, `0060.btl`, `0060.dlg`, `0061.btl`, `0062.btl`, `0065.btl`, `0067.btl`, `0068.btl`, `0070.btl`, `0071.btl`, `0073.btl`, `0075.btl`, `0075.dlg`, `0076.btl`, `0082.btl`, `0086.btl`, `0086.dlg`, `0087.btl`, `0087.dlg`, `0088.btl`, `0089.btl`, `0090.btl`, `0090.dlg`, `0093.btl`, `0101.btl`, `0101.dlg`, `0104.btl`, `0104.dlg`, `0106.btl`, `0107.btl`, `0111.btl`, `0111.dlg`, `0115.btl`, `0115.dlg`, `0121.btl`, `0121.dlg`, `0124.btl`, `0124.dlg`, `0125.btl`, `0125.dlg`, `0126.btl`, `0126.dlg`, `0131.btl`, `0131.dlg`, `0135.btl`, `0137.btl`, `0152.btl`, `0152.dlg`, `0153.btl`, `0155.btl`, `0163.btl`, `0165.btl`, `0173.btl`, `0179.dlg`, `0181.btl`, `0181.dlg`, `0183.btl`, `0191.btl`, `0194.btl`, `0194.dlg`, `0199.btl`, `0208.btl`, `0210.btl`, `0210.dlg`, `0213.btl`, `0213.dlg`, `0216.btl`, `0230.btl`, `0230.dlg`, `0240.btl`, `0240.dlg`, `0241.btl`, `0242.btl`, `0242.dlg`, `0270.btl`, `0370.btl`, `0421.dlg`, `0422.btl`, `0422.dlg`, `0423.dlg`, `0424.dlg`, `0425.dlg`, `0426.dlg`, `0427.dlg`, `0428.dlg`, `0429.btl`, `0429.dlg`, `0430.dlg`, `0431.dlg`, `0432.dlg`, `0433.dlg`, `0434.dlg`, `0435.dlg`, `0436.dlg`, `0437.dlg`, `0438.dlg`, `0439.dlg`, `0440.btl`, `0440.dlg`, `0441.dlg`, `0442.dlg`, `0443.dlg`

Added (4): `0460.btl`, `0460.dlg`, `0461.btl`, `0461.dlg`

### Chars

Changed (44): `0002.chr`, `0011.chr`, `0031.chr`, `0036.chr`, `0053.chr`, `0054.chr`, `0072.chr`, `0078.chr`, `0096.chr`, `0107.chr`, `0128.chr`, `0136.chr`, `0177.chr`, `0250.chr`, `0314.chr`, `0388.chr`, `0404.chr`, `0417.chr`, `0418.chr`, `0419.chr`, `0423.chr`, `0425.chr`, `0431.chr`, `0433.chr`, `0469.chr`, `0470.chr`, `0471.chr`, `0472.chr`, `0473.chr`, `0475.chr`, `0476.chr`, `0477.chr`, `0478.chr`, `0488.chr`, `0497.chr`, `0498.chr`, `0507.chr`, `0516.chr`, `0517.chr`, `0537.chr`, `0543.chr`, `0620.chr`, `0624.chr`, `0625.chr`

Added (6): `0630.chr`, `0631.chr`, `0632.chr`, `0633.chr`, `0634.chr`, `0635.chr`

### Chps

Changed (9): `0002.cpr`, `0027.cpr`, `0028.cpr`, `0041.cpr`, `0044.cpr`, `0045.cpr`, `0061.cpr`, `0073.cpr`, `0082.cpr`

Added (2): `0091.clg`, `0091.cpr`

### Flds

Changed (12): `0011.flg`, `0101.fld`, `0102.fld`, `0103.fld`, `0119.fld`, `0122.fld`, `0123.fld`, `0123.flg`, `0125.fld`, `0144.fld`, `0174.fld`, `0218.fld`

Added (2): `0230.fld`, `0230.flg`

### Obss

Changed (7): `0280.obs`, `0287.obs`, `0598.obs`, `0599.obs`, `0792.obs`, `0849.obs`, `0850.obs`

Added (0): None

## Table record indices

These are exact zero-based record indices changed in each fixed data table.

- `Abi.dat` changed (8): 149, 150, 169, 170, 171, 172, 173, 176
- `Abi.dat` added: None
- `AI.dat` changed (3): 8, 22, 23
- `AI.dat` added: 46, 47
- `Attack.dat` changed (282): 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 68, 69, 70, 71, 72, 77, 78, 79, 80, 81, 82, 83, 84, 85, 86, 87, 88, 89, 90, 91, 92, 93, 94, 95, 96, 97, 98, 99, 100, 101, 102, 103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120, 121, 122, 123, 124, 125, 126, 127, 128, 129, 130, 131, 132, 142, 143, 144, 145, 146, 147, 148, 149, 150, 151, 152, 153, 154, 155, 156, 157, 158, 159, 160, 161, 163, 164, 165, 170, 171, 172, 173, 174, 175, 176, 177, 178, 179, 180, 181, 182, 183, 184, 185, 186, 187, 188, 189, 190, 191, 192, 193, 194, 195, 196, 197, 198, 199, 200, 201, 202, 203, 204, 205, 206, 207, 208, 209, 210, 211, 212, 213, 214, 215, 225, 226, 227, 228, 229, 230, 231, 232, 233, 243, 244, 245, 246, 247, 248, 249, 250, 251, 252, 253, 254, 255, 256, 257, 258, 259, 260, 275, 276, 277, 278, 279, 284, 285, 286, 287, 288, 289, 290, 291, 292, 293, 294, 295, 344, 345, 346, 347, 348, 349, 350, 354, 355, 356, 357, 358, 359, 361, 362, 363, 364, 365, 366, 367, 370, 371, 374, 381, 382, 383, 384, 385, 386, 389, 390, 391, 395, 396, 397, 398, 399, 400, 401, 402, 403, 404, 406
- `Attack.dat` added: 407
- `Item.dat` changed (47): 1, 2, 7, 9, 12, 13, 14, 16, 17, 18, 19, 20, 22, 23, 24, 25, 26, 27, 30, 31, 32, 33, 35, 36, 37, 38, 39, 40, 42, 43, 45, 46, 47, 48, 51, 53, 54, 55, 56, 57, 58, 60, 61, 66, 82, 133, 180
- `Item.dat` added: None
- `Job.dat` changed (5): 17, 29, 82, 87, 92
- `Job.dat` added: None

## Translation-project warning

The 1.04a `alpha.dll` differs from 1.03, and the patch changes archives currently used by the English translation launcher. The launcher hooks and translation mappings must be revalidated against 1.04a before treating the current translation build as compatible. Keep the untouched Disk 0 setup files as the rollback source.
