#!/usr/bin/env python3
"""Verify real Windows GDI family/weight selection, without installing fonts.

The fonts are loaded privately into this process and removed in finally.
This is a Windows font-mapper test, not a PowerPoint UI test.
SPDX-License-Identifier: OFL-1.1
"""
from __future__ import annotations

import ctypes as c
from ctypes import wintypes as w
import argparse
import hashlib
import json
import os
from pathlib import Path

from fontTools.ttLib import TTFont, newTable

ROOT = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--installed', action='store_true',
                        help='Verify the globally installed family without loading private fonts.')
    args = parser.parse_args()
    if os.name != "nt":
        raise SystemExit("This verification requires Windows.")
    report_path = ROOT / "verification/build-report.json"
    build = json.loads(report_path.read_text(encoding="utf-8"))
    paths = [ROOT / "fonts" / item["output"] for item in build["fonts"]]
    gdi = c.WinDLL("gdi32", use_last_error=True)
    gdi.AddFontResourceExW.argtypes = [w.LPCWSTR, w.DWORD, c.c_void_p]
    gdi.AddFontResourceExW.restype = c.c_int
    gdi.RemoveFontResourceExW.argtypes = [w.LPCWSTR, w.DWORD, c.c_void_p]
    gdi.RemoveFontResourceExW.restype = w.BOOL
    gdi.CreateCompatibleDC.argtypes = [w.HDC]
    gdi.CreateCompatibleDC.restype = w.HDC
    gdi.DeleteDC.argtypes = [w.HDC]
    gdi.DeleteDC.restype = w.BOOL
    gdi.CreateFontW.argtypes = ([c.c_int] * 5 + [w.DWORD] * 8 + [w.LPCWSTR])
    gdi.CreateFontW.restype = w.HFONT
    gdi.SelectObject.argtypes = [w.HDC, w.HGDIOBJ]
    gdi.SelectObject.restype = w.HGDIOBJ
    gdi.DeleteObject.argtypes = [w.HGDIOBJ]
    gdi.DeleteObject.restype = w.BOOL
    gdi.GetFontData.argtypes = [w.HDC, w.DWORD, w.DWORD, c.c_void_p, w.DWORD]
    gdi.GetFontData.restype = w.DWORD
    gdi.GetTextFaceW.argtypes = [w.HDC, c.c_int, w.LPWSTR]
    gdi.GetTextFaceW.restype = c.c_int
    gdi.GetGlyphIndicesW.argtypes = [w.HDC, w.LPCWSTR, c.c_int,
                                   c.POINTER(w.WORD), w.DWORD]
    gdi.GetGlyphIndicesW.restype = w.DWORD
    sample = "イーハトーヴォのすきとおった風、夏でも底に冷たさをもつ青いそら。"
    results = []
    loaded = []
    dc = None
    try:
        for path in ([] if args.installed else paths):
            count = gdi.AddFontResourceExW(str(path), 0x10, None)  # FR_PRIVATE
            if count == 0:
                raise OSError(f"Windows rejected {path.name}")
            loaded.append(path)
        dc = gdi.CreateCompatibleDC(None)
        if not dc:
            raise c.WinError(c.get_last_error())

        def table_bytes(tag: str) -> bytes:
            tag_int = int.from_bytes(tag.encode("ascii"), "little")
            size = gdi.GetFontData(dc, tag_int, 0, None, 0)
            if size == 0xFFFFFFFF:
                raise OSError(f"GetFontData failed for {tag}")
            buffer = c.create_string_buffer(size)
            if gdi.GetFontData(dc, tag_int, 0, buffer, size) != size:
                raise OSError(f"GetFontData length mismatch for {tag}")
            return buffer.raw

        family_choices = [(entry, name) for entry in build["families"]
                          for name in [entry["family"], entry["family_ja"]]]
        for family_config, family in family_choices:
            for charset in [1, 128]:  # DEFAULT_CHARSET / SHIFTJIS_CHARSET
                for step, weight in enumerate([400, 700, 400]):
                    style = "Bold" if weight == 700 else "Regular"
                    item = next(item for item in build["fonts"]
                                if item["style"] == style and item["family"] == family_config["family"])
                    path = ROOT / "fonts" / item["output"]
                    handle = gdi.CreateFontW(-48, 0, 0, 0, weight,
                                            0, 0, 0, charset, 4, 0, 4, 0, family)
                    if not handle:
                        raise c.WinError(c.get_last_error())
                    old = gdi.SelectObject(dc, handle)
                    try:
                        matches = []
                        with TTFont(path, lazy=True) as expected:
                            for tag in ["glyf", "loca", "hmtx", "vmtx", "hhea", "vhea", "OS/2", "name"]:
                                if table_bytes(tag) != expected.reader[tag]:
                                    raise AssertionError(f"Wrong mapped font: {family}/{weight}/{tag}")
                                matches.append(tag)
                            parsed_name = newTable("name")
                            parsed_name.decompile(table_bytes("name"), expected)
                            postscript = parsed_name.getDebugName(6)
                        face_buffer = c.create_unicode_buffer(128)
                        gdi.GetTextFaceW(dc, len(face_buffer), face_buffer)
                        indices = (w.WORD * len(sample))()
                        count = gdi.GetGlyphIndicesW(dc, sample, len(sample), indices, 1)
                        if count == 0xFFFFFFFF or any(i == 0xFFFF for i in indices):
                            raise AssertionError("Japanese sample glyphs missing.")
                        results.append({
                            "variant": family_config["variant"],
                            "family_requested": family, "charset": charset,
                            "sequence_step": step + 1, "weight_requested": weight,
                            "resolved_face": face_buffer.value,
                            "resolved_postscript_name": postscript,
                            "exact_table_matches": matches,
                            "source_glyf_sha256": hashlib.sha256(table_bytes("glyf")).hexdigest(),
                            "all_japanese_sample_glyphs_present": True,
                            "status": "PASS",
                        })
                    finally:
                        gdi.SelectObject(dc, old)
                        gdi.DeleteObject(handle)
    finally:
        if dc:
            gdi.DeleteDC(dc)
        for path in reversed(loaded):
            gdi.RemoveFontResourceExW(str(path), 0x10, None)
    report = {
        "status": "PASS", "font_version": build["version"], "test": "Windows GDI actual selected font tables",
        "method": ("Installed fonts only; no AddFontResource call; family + 400 -> 700 -> 400"
                   if args.installed else
                   "Private process-only load; family + 400 -> 700 -> 400; no installation"),
        "powerpoint_ui_test": "Not performed by this script", "sample": sample,
        "results": results,
    }
    dest = ROOT / ('verification/installed-windows-gdi-report.json' if args.installed
                   else 'verification/windows-gdi-report.json')
    dest.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {len(results)} Windows selections; actual Regular -> Bold -> Regular tables matched.")


if __name__ == "__main__":
    main()
