#!/usr/bin/env python3
"""Build metadata-only Regular/Bold families from Gen Shin Gothic 1.002.

SPDX-License-Identifier: OFL-1.1
The input and output fonts remain under SIL OFL 1.1 (see licenses/).
Only fontTools is required. No font installation or network access is performed.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import struct
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.ttLib.sfnt import SFNTWriter, calcChecksum

ROOT = Path(__file__).resolve().parent
VERSION = "1.500"
WIDTHS = {
    "standard": {"source_prefix": "GenShinGothic", "family": "Genritsu Gothic",
                 "family_ja": "源律ゴシック", "ps_prefix": "GenritsuGothic"},
    "proportional": {"source_prefix": "GenShinGothic-P", "family": "Genritsu Gothic P",
                     "family_ja": "源律ゴシックP", "ps_prefix": "GenritsuGothicP"},
    "monospace": {"source_prefix": "GenShinGothic-Monospace", "family": "Genritsu Gothic Mono",
                  "family_ja": "源律ゴシック等幅", "ps_prefix": "GenritsuGothicMono"},
}

# Each family has two Office styles. Its name identifies the source of the upright face.
def family_config(width: str, normal: str) -> dict:
    base = WIDTHS[width]
    return {
        "source_prefix": base["source_prefix"],
        "normal": normal,
        "family": f"{base['family']} ({normal})",
        "family_ja": f"{base['family_ja']}（{normal}）",
        "ps_prefix": base["ps_prefix"] + normal,
    }


IDENTITY_IDS = {1, 2, 3, 4, 5, 6, 16, 17, 18, 20, 21, 22, 25}
CHANGED_TABLES = {"name", "OS/2", "head"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def raw_tables(font: TTFont) -> dict[str, bytes]:
    return {str(tag): font.reader[tag] for tag in font.reader.keys()}


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def validate_source(font: TTFont, source_style: str, source_prefix: str) -> None:
    require(font.sfntVersion == "\x00\x01\x00\x00" and "glyf" in font,
            "Expected a TrueType outline font, not CFF/WOFF/a collection.")
    require(not ({"fvar", "STAT", "DSIG"} & set(font.keys())),
            "Variable, STAT, or signed fonts need separate handling.")
    require(font["name"].getDebugName(6) == f"{source_prefix}-{source_style}",
            f"Expected {source_prefix}-{source_style}.ttf for this variant.")
    require("SIL Open Font License" in (font["name"].getDebugName(13) or ""),
            "This script expects the OFL edition of Gen Shin Gothic.")
    require(font["OS/2"].usWeightClass == {"Regular": 400, "Medium": 500, "Bold": 700}[source_style],
            "Unexpected input weight class.")
    require(font["OS/2"].fsSelection & ((1 << 0) | (1 << 9)) == 0,
            "An upright input font is required.")


def build_one(source: Path, output: Path, style: str, family: str,
              family_ja: str, ps_prefix: str) -> dict:
    source_bytes = source.read_bytes()
    font = TTFont(io.BytesIO(source_bytes), lazy=True,
                  recalcBBoxes=False, recalcTimestamp=False)
    tables = raw_tables(font)
    source_hash = sha(source_bytes)
    ps_name = f"{ps_prefix}-{style}"
    name = font["name"]
    # Replace identity strings in EVERY original platform/language. Keep all
    # copyright, designer, trademark, description and license records intact.
    locales = {(r.platformID, r.platEncID, r.langID) for r in name.names
               if r.nameID in IDENTITY_IDS}
    locales |= {(1, 0, 0), (3, 1, 0x409), (3, 1, 0x411)}
    name.names = [r for r in name.names if r.nameID not in IDENTITY_IDS]
    for platform, encoding, language in sorted(locales):
        localized = family_ja if platform == 3 and language == 0x411 else family
        values = {
            1: localized, 2: style,
            3: f"{VERSION};Personal;{ps_name};{source_hash[:16]}",
            4: localized if style == "Regular" else f"{localized} Bold",
            5: f"Version {VERSION}; metadata-only derivative of Gen Shin Gothic 1.002",
            6: ps_name, 16: localized, 17: style,
        }
        for name_id, value in values.items():
            name.setName(value, name_id, platform, encoding, language)
    # IDs 21/22 are unnecessary for this simple WWS-conformant family.
    # ID 20 is for CID PostScript fonts, and ID 25 for variable fonts; omit.
    tables["name"] = name.compile(font)

    # Patch raw bytes, avoiding any possible normalization/recompilation of
    # glyphs, hints, shaping, advances, kerning, line metrics, or PANOSE.
    os2 = bytearray(tables["OS/2"])
    struct.pack_into(">H", os2, 4, 400 if style == "Regular" else 700)
    selection = struct.unpack_from(">H", os2, 62)[0]
    selection &= ~((1 << 0) | (1 << 5) | (1 << 6) | (1 << 9))
    selection |= 1 << (6 if style == "Regular" else 5)
    # Preserve bit 7 USE_TYPO_METRICS, and the original OS/2 table version.
    struct.pack_into(">H", os2, 62, selection)
    tables["OS/2"] = bytes(os2)
    head = bytearray(tables["head"])
    struct.pack_into(">I", head, 4, round(float(VERSION) * 65536))  # derivative revision, 16.16 fixed
    mac_style = struct.unpack_from(">H", head, 44)[0] & ~3
    struct.pack_into(">H", head, 44, mac_style | (style == "Bold"))
    tables["head"] = bytes(head)

    buffer = io.BytesIO()
    writer = SFNTWriter(buffer, len(tables), font.sfntVersion)
    # SFNTWriter recalculates directory checksums and head.checkSumAdjustment.
    for tag in sorted(tables):
        writer[tag] = tables[tag]
    writer.close()
    result = buffer.getvalue()
    require(calcChecksum(result) == 0xB1B0AFBA, "Invalid whole-font checksum.")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(result)
    font.close()
    return verify_one(source, output, style, family, family_ja, ps_prefix)


def verify_one(source: Path, output: Path, style: str, family: str,
               family_ja: str, ps_prefix: str) -> dict:
    with TTFont(source, lazy=True) as original, TTFont(output, lazy=True) as built:
        before, after = raw_tables(original), raw_tables(built)
        require(before.keys() == after.keys(), "Font tables were added or removed.")
        untouched = sorted(set(before) - CHANGED_TABLES)
        for tag in untouched:
            require(before[tag] == after[tag], f"Layout/outline table changed: {tag}")
        # Also enforce exact preservation within the two edited metric tables.
        for tag, allowed in [("OS/2", set(range(4, 6)) | set(range(62, 64))),
                             ("head", set(range(4, 12)) | set(range(44, 46)))]:
            require(len(before[tag]) == len(after[tag]), f"{tag} length changed.")
            require(all(a == b or i in allowed
                        for i, (a, b) in enumerate(zip(before[tag], after[tag]))),
                    f"An unintended {tag} field changed.")
        original_notices = [(r.nameID, r.platformID, r.platEncID, r.langID, r.string)
                            for r in original["name"].names if r.nameID not in IDENTITY_IDS]
        retained_notices = [(r.nameID, r.platformID, r.platEncID, r.langID, r.string)
                            for r in built["name"].names if r.nameID not in IDENTITY_IDS]
        require(original_notices == retained_notices, "Original notices changed.")
        for r in built["name"].names:
            if r.nameID in {1, 16}:
                expected = family_ja if r.platformID == 3 and r.langID == 0x411 else family
                require(r.toUnicode() == expected, "Family-name mismatch.")
            if r.nameID in {2, 17}:
                require(r.toUnicode() == style, "Subfamily-name mismatch.")
            if r.nameID == 6:
                require(r.toUnicode() == f"{ps_prefix}-{style}", "PostScript-name mismatch.")
        o = built["OS/2"]
        h = built["head"]
        require(o.usWeightClass == (400 if style == "Regular" else 700), "Wrong weight.")
        require(o.fsSelection & 0x61 == (0x40 if style == "Regular" else 0x20),
                "Wrong Regular/Bold/Italic selection bits.")
        require(h.macStyle & 3 == (0 if style == "Regular" else 1), "Wrong macStyle.")
        require(calcChecksum(output.read_bytes()) == 0xB1B0AFBA, "Invalid checksum.")
        return {
            "source": source.name, "source_sha256": sha(source.read_bytes()),
            "output": output.name, "output_sha256": sha(output.read_bytes()),
            "style": style, "glyph_count": built["maxp"].numGlyphs,
            "weight_class": o.usWeightClass, "fsSelection": o.fsSelection,
            "macStyle": h.macStyle, "identical_tables": untouched,
            "identical_table_sha256": {tag: sha(after[tag]) for tag in untouched},
            "all_other_bytes_in_OS2_and_head_preserved": True,
            "original_copyright_and_license_names_preserved": True,
            "metrics": {
                "unitsPerEm": h.unitsPerEm,
                **{key: getattr(o, key) for key in
                   ["sTypoAscender", "sTypoDescender", "sTypoLineGap",
                    "usWinAscent", "usWinDescent", "fsType"]},
                "hhea": {key: getattr(built["hhea"], key)
                         for key in ["ascent", "descent", "lineGap"]},
            },
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=["all", *WIDTHS], default="all")
    parser.add_argument("--normal", choices=["Regular", "Medium"],
                        help="Build only families with this source weight as their regular style")
    parser.add_argument("--source-dir", type=Path, default=ROOT / "source/upstream")
    parser.add_argument("--regular", type=Path, help="Source upright TTF for the output Regular face")
    parser.add_argument("--bold", type=Path)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "fonts")
    parser.add_argument("--family")
    parser.add_argument("--family-ja")
    parser.add_argument("--ps-prefix")
    parser.add_argument("--report", type=Path, default=ROOT / "verification/build-report.json")
    args = parser.parse_args()
    custom = any([args.regular, args.bold, args.family, args.family_ja, args.ps_prefix])
    require(not custom or args.variant != "all", "Custom paths/names require a single --variant.")
    widths = WIDTHS if args.variant == "all" else [args.variant]
    # Old single-family invocations select the Medium-derived design by default.
    normals = [args.normal] if args.normal else (["Medium"] if custom else ["Regular", "Medium"])
    chosen = [(width, family_config(width, normal)) for width in widths for normal in normals]
    plans = []
    for key, config in chosen:
        family = args.family or config["family"]
        family_ja = args.family_ja or config["family_ja"]
        ps_prefix = args.ps_prefix or config["ps_prefix"]
        require(bool(re.fullmatch(r"[A-Za-z0-9-]{1,52}", ps_prefix)),
                "PostScript prefix must be 1-52 ASCII letters, digits or hyphens.")
        for name in (family, family_ja):
            require(bool(name.strip()) and len(name.encode("utf-16-le")) // 2 <= 31,
                    "Family names must have 1-31 UTF-16 code units for Windows.")
            require(not any(x in name.lower() for x in ["source", "gen shin", "源真"]),
                    "Use an independent derivative name, without Source/Gen Shin/源真.")
        sources = [args.regular or args.source_dir / f"{config['source_prefix']}-{config['normal']}.ttf",
                   args.bold or args.source_dir / f"{config['source_prefix']}-Bold.ttf"]
        outputs = [args.out_dir / f"{ps_prefix}-{s}.ttf" for s in ("Regular", "Bold")]
        plans.append((key, config, family, family_ja, ps_prefix, sources, outputs))
    all_sources = {p.resolve() for plan in plans for p in plan[5]}
    all_outputs = [p.resolve() for plan in plans for p in plan[6]]
    require(not all_sources.intersection(all_outputs), "Never overwrite source fonts.")
    require(len(set(all_outputs)) == len(all_outputs), "Output filenames must be unique.")
    for _, config, _, _, _, sources, _ in plans:
        for source, style in zip(sources, (config["normal"], "Bold")):
            with TTFont(source, lazy=True) as font:
                validate_source(font, style, config["source_prefix"])
    reports, families = [], []
    for key, config, family, family_ja, ps_prefix, sources, outputs in plans:
        families.append({"variant": key, "normal": config["normal"], "family": family, "family_ja": family_ja})
        for source, output, style in zip(sources, outputs, ("Regular", "Bold")):
            item = build_one(source, output, style, family, family_ja, ps_prefix)
            item.update(variant=key, family=family, family_ja=family_ja)
            reports.append(item)
    report = {"version": VERSION, "status": "PASS", "families": families, "fonts": reports}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for item in reports:
        print(f"PASS {item['output']}: {item['glyph_count']} glyphs; "
              f"{len(item['identical_tables'])} unchanged tables; weight={item['weight_class']}")


if __name__ == "__main__":
    main()
