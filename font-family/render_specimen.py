#!/usr/bin/env python3
"""Render the two normal weights and their shared bold for each width from actual TTFs. SPDX-License-Identifier: OFL-1.1"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from build_fonts import WIDTHS, family_config

ROOT = Path(__file__).resolve().parent
# Miyazawa Kenji, Polano no Hiroba (public domain), excerpt.
# https://www.aozora.gr.jp/cards/000081/files/1935_19925.html
SAMPLE = "イーハトーヴォのすきとおった風、\n夏でも底に冷たさをもつ青いそら、\nうつくしい森で飾られたモリーオ市、\n郊外のぎらぎらひかる草の波。\nHamburgefontsiv 0123456789"

def main():
    image = Image.new("RGB", (2112, 1110), "white")
    draw = ImageDraw.Draw(image)
    base = str(ROOT / "fonts/GenritsuGothicRegular-Regular.ttf")
    title = ImageFont.truetype(base, 32)
    label = ImageFont.truetype(base, 22)
    draw.text((48, 26), "源律ゴシック / Genritsu Gothic", font=title, fill="#202020")
    for row, (width, config) in enumerate(WIDTHS.items()):
        y = 100 + row * 330
        draw.text((48, y), config["family_ja"] + " / " + config["family"], font=label, fill="#404040")
        for x, normal, style in [(48, "Regular", "Regular"), (744, "Medium", "Regular"), (1440, "Medium", "Bold")]:
            prefix = family_config(width, normal)["ps_prefix"]
            draw.text((x, y + 38), normal if style == "Regular" else "Bold", font=label, fill="#666666")
            font = ImageFont.truetype(str(ROOT / f"fonts/{prefix}-{style}.ttf"), 32)
            box = draw.multiline_textbbox((x, y + 76), SAMPLE, font=font, spacing=12)
            assert box[2] <= x + 648 and box[3] <= y + 310, box
            draw.multiline_text((x, y + 76), SAMPLE, font=font, fill="#111111", spacing=12)
    out = ROOT / "verification/specimen.png"
    image.save(out)
    print(out.name)

if __name__ == "__main__": main()
