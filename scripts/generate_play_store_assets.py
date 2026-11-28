#!/usr/bin/env python3
"""
Composites official Google Play Store graphic assets (`store_listing/`) and `metadata.json`
from real 3D Godot 4.3 viewport renders (`godot_client/build/raw_scene_*.png`).

Outputs:
  - store_listing/icon-512x512.png                      (512 x 512 RGBA PNG, < 1 MB)
  - store_listing/feature-graphic-1024x500.png          (1024 x 500 RGB PNG, < 1 MB)
  - store_listing/phone-1-starlight-plaza-1920x1080.png (1920 x 1080 RGB PNG)
  - store_listing/phone-2-dti-runway-1920x1080.png      (1920 x 1080 RGB PNG)
  - store_listing/phone-3-homes-stargates-1920x1080.png (1920 x 1080 RGB PNG)
  - store_listing/phone-4-dragon-boss-arena-1920x1080.png (1920 x 1080 RGB PNG)
  - store_listing/tablet7-1-starlight-plaza-1920x1200.png (1920 x 1200 RGB PNG)
  - store_listing/tablet7-2-dti-runway-1920x1200.png      (1920 x 1200 RGB PNG)
  - store_listing/tablet10-1-homes-stargates-2560x1600.png (2560 x 1600 RGB PNG)
  - store_listing/tablet10-2-dragon-boss-arena-2560x1600.png (2560 x 1600 RGB PNG)
  - store_listing/metadata.json
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont


REPO_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = REPO_ROOT / "godot_client" / "build"
OUT_DIR = REPO_ROOT / "store_listing"


FONT_CANDIDATES_BOLD = [
    "/usr/share/fonts/truetype/quicksand/Quicksand-Bold.ttf",
    "/usr/share/fonts/truetype/ubuntu/Ubuntu-B.ttf",
    "/usr/share/fonts/truetype/open-sans/OpenSans-ExtraBold.ttf",
    "/usr/share/fonts/truetype/lato/Lato-Black.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]

FONT_CANDIDATES_MEDIUM = [
    "/usr/share/fonts/truetype/quicksand/Quicksand-Medium.ttf",
    "/usr/share/fonts/truetype/ubuntu/Ubuntu-M.ttf",
    "/usr/share/fonts/truetype/open-sans/OpenSans-SemiBold.ttf",
    "/usr/share/fonts/truetype/lato/Lato-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for p in candidates:
        fp = Path(p)
        if fp.exists():
            return ImageFont.truetype(str(fp), size=size)
    return ImageFont.load_default()


def center_crop_resize(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    src_w, src_h = img.size
    target_ratio = target_w / target_h
    src_ratio = src_w / src_h
    if src_ratio > target_ratio:
        new_w = int(round(src_h * target_ratio))
        left = (src_w - new_w) // 2
        cropped = img.crop((left, 0, left + new_w, src_h))
    else:
        new_h = int(round(src_w / target_ratio))
        top = (src_h - new_h) // 2
        cropped = img.crop((0, top, src_w, top + new_h))
    return cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)


def add_screenshot_caption_bar(
    base_img: Image.Image,
    badge_text: str,
    headline: str,
    subline: str,
    accent_rgb: tuple[int, int, int],
) -> Image.Image:
    w, h = base_img.size
    canvas = base_img.convert("RGBA")
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    scale = h / 1080.0
    pad_x = int(42 * scale)
    pad_bottom = int(34 * scale)
    card_h = int(132 * scale)
    card_w = min(int(1080 * scale), w - pad_x * 2)
    card_top = h - pad_bottom - card_h

    draw.rounded_rectangle(
        [pad_x, card_top, pad_x + card_w, card_top + card_h],
        radius=int(24 * scale),
        fill=(15, 23, 42, 218),
        outline=(*accent_rgb, 215),
        width=max(2, int(3 * scale)),
    )

    badge_font = load_font(FONT_CANDIDATES_BOLD, int(20 * scale))
    title_font = load_font(FONT_CANDIDATES_BOLD, int(34 * scale))
    sub_font = load_font(FONT_CANDIDATES_MEDIUM, int(22 * scale))

    badge_bbox = draw.textbbox((0, 0), badge_text, font=badge_font)
    badge_w = (badge_bbox[2] - badge_bbox[0]) + int(28 * scale)
    badge_h = int(34 * scale)
    bx = pad_x + int(24 * scale)
    by = card_top - badge_h // 2
    draw.rounded_rectangle(
        [bx, by, bx + badge_w, by + badge_h],
        radius=badge_h // 2,
        fill=(*accent_rgb, 255),
    )
    draw.text(
        (bx + int(14 * scale), by + int(5 * scale)),
        badge_text,
        font=badge_font,
        fill=(15, 23, 42, 255),
    )

    draw.text(
        (pad_x + int(26 * scale), card_top + int(24 * scale)),
        headline,
        font=title_font,
        fill=(248, 250, 252, 255),
    )
    draw.text(
        (pad_x + int(26 * scale), card_top + int(76 * scale)),
        subline,
        font=sub_font,
        fill=(203, 213, 225, 255),
    )

    # Top-right invite-only safety pill
    pill_txt = "INVITE-ONLY • PARENT MODERATED • ZERO ADS"
    pill_font = load_font(FONT_CANDIDATES_BOLD, int(18 * scale))
    pb = draw.textbbox((0, 0), pill_txt, font=pill_font)
    pw = (pb[2] - pb[0]) + int(32 * scale)
    ph = int(38 * scale)
    px = w - pad_x - pw
    py = int(28 * scale)
    draw.rounded_rectangle(
        [px, py, px + pw, py + ph],
        radius=ph // 2,
        fill=(15, 23, 42, 210),
        outline=(56, 189, 248, 190),
        width=max(2, int(2 * scale)),
    )
    draw.text(
        (px + int(16 * scale), py + int(8 * scale)),
        pill_txt,
        font=pill_font,
        fill=(224, 242, 254, 255),
    )

    merged = Image.alpha_composite(canvas, overlay)
    return merged.convert("RGB")


def build_icon_512() -> Path:
    # Full-bleed 512x512 RGBA icon (Google Play applies corner masking automatically)
    size = 512
    bg = Image.new("RGBA", (size, size), (15, 23, 42, 255))
    px = bg.load()
    for y in range(size):
        ty = y / (size - 1)
        for x in range(size):
            tx = x / (size - 1)
            diag = 0.55 * ty + 0.45 * tx
            if diag < 0.52:
                u = diag / 0.52
                r = int(15 + (62 - 15) * u)
                g = int(23 + (18 - 23) * u)
                b = int(42 + (108 - 42) * u)
            else:
                u = (diag - 0.52) / 0.48
                r = int(62 + (219 - 62) * u)
                g = int(18 + (39 - 18) * u)
                b = int(108 + (119 - 108) * u)
            px[x, y] = (r, g, b, 255)

    # Blend subtle 3D Starlight glow from raw_icon_hero.png if available
    hero_path = RAW_DIR / "raw_icon_hero.png"
    if hero_path.exists():
        hero = Image.open(hero_path).convert("RGBA").resize((size, size), Image.Resampling.LANCZOS)
        soft = hero.filter(ImageFilter.GaussianBlur(radius=10))
        bg = Image.blend(bg, soft, alpha=0.20)

    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([54, 54, 458, 458], outline=(56, 189, 248, 155), width=10)
    gdraw.ellipse([76, 76, 436, 436], fill=(30, 27, 75, 118))

    # Sparkle stars
    for sx, sy, sr, col in [
        (106, 112, 10, (254, 240, 138, 235)),
        (412, 118, 8, (56, 189, 248, 235)),
        (96, 392, 8, (244, 114, 182, 235)),
        (416, 386, 10, (52, 211, 153, 235)),
    ]:
        gdraw.polygon(
            [
                (sx, sy - sr * 2),
                (sx + sr // 2, sy - sr // 2),
                (sx + sr * 2, sy),
                (sx + sr // 2, sy + sr // 2),
                (sx, sy + sr * 2),
                (sx - sr // 2, sy + sr // 2),
                (sx - sr * 2, sy),
                (sx - sr // 2, sy - sr // 2),
            ],
            fill=col,
        )

    # Crisp Royal Starlight Crown centerpiece (safe inside 512x512 central zone)
    crown_pts = [
        (124, 336),
        (152, 188),
        (214, 250),
        (256, 142),
        (298, 250),
        (360, 188),
        (388, 336),
    ]
    gdraw.polygon(crown_pts, fill=(251, 191, 36, 255), outline=(255, 255, 255, 255))
    # Thicken crown outline cleanly
    gdraw.line(crown_pts + [crown_pts[0]], fill=(255, 255, 255, 255), width=9, joint="curve")
    gdraw.rounded_rectangle([130, 348, 382, 384], radius=18, fill=(245, 158, 11, 255), outline=(255, 255, 255, 255), width=6)

    # Jewels
    for jx, jy, jr, jcol in [
        (256, 126, 18, (56, 189, 248, 255)),
        (148, 172, 14, (244, 114, 182, 255)),
        (364, 172, 14, (52, 211, 153, 255)),
        (256, 286, 22, (236, 72, 153, 255)),
        (196, 298, 12, (56, 189, 248, 255)),
        (316, 298, 12, (52, 211, 153, 255)),
    ]:
        gdraw.ellipse([jx - jr, jy - jr, jx + jr, jy + jr], fill=jcol, outline=(255, 255, 255, 245), width=4)

    out = Image.alpha_composite(bg, glow)
    out_path = OUT_DIR / "icon-512x512.png"
    out.save(out_path, format="PNG", optimize=True)
    return out_path


def build_feature_graphic_1024x500(scene1: Image.Image, scene2: Image.Image) -> Path:
    w, h = 1024, 500
    right_render = center_crop_resize(scene1, 680, 500).convert("RGBA")
    runway_inset = center_crop_resize(scene2, 260, 165).convert("RGBA")

    canvas = Image.new("RGBA", (w, h), (15, 23, 42, 255))
    canvas.paste(right_render, (344, 0))

    # Smooth horizontal gradient fade from left navy/magenta brand panel into live 3D world render
    grad = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gpx = grad.load()
    for y in range(h):
        ty = y / (h - 1)
        base_r = int(15 + 28 * ty)
        base_g = int(23 - 5 * ty)
        base_b = int(42 + 46 * ty)
        for x in range(w):
            if x < 380:
                alpha = 250
            elif x < 690:
                u = (x - 380) / 310.0
                alpha = int(250 * (1.0 - math.sin(u * math.pi * 0.5)))
            else:
                alpha = 28
            gpx[x, y] = (base_r, base_g, base_b, alpha)

    canvas = Image.alpha_composite(canvas, grad)

    # Framed DTI Runway inset card on bottom-right
    frame = Image.new("RGBA", (272, 177), (15, 23, 42, 235))
    fdraw = ImageDraw.Draw(frame)
    fdraw.rounded_rectangle([0, 0, 271, 176], radius=16, fill=(15, 23, 42, 235), outline=(244, 114, 182, 235), width=3)
    frame.paste(runway_inset, (6, 6))
    canvas.alpha_composite(frame, (724, 296))

    draw = ImageDraw.Draw(canvas)
    pill_font = load_font(FONT_CANDIDATES_BOLD, 16)
    title_font = load_font(FONT_CANDIDATES_BOLD, 54)
    sub_font = load_font(FONT_CANDIDATES_MEDIUM, 22)
    chip_font = load_font(FONT_CANDIDATES_BOLD, 16)

    draw.rounded_rectangle([42, 44, 344, 78], radius=17, fill=(56, 189, 248, 255))
    draw.text((58, 51), "INVITE-ONLY FAMILY 3D WORLD", font=pill_font, fill=(15, 23, 42, 255))

    draw.text((42, 102), "Ella's World", font=title_font, fill=(255, 255, 255, 255))
    draw.text((44, 172), "3D Friends Hangout, Couture", font=sub_font, fill=(244, 114, 182, 255))
    draw.text((44, 202), "Runway, Sky Obbies & Homes", font=sub_font, fill=(226, 232, 240, 255))

    chips = [
        ("Fashion Show & Pets", (236, 72, 153, 230)),
        ("Sky Obby & Boss Co-Op", (14, 165, 233, 230)),
        ("Parent Admin & Zero Ads", (16, 185, 129, 230)),
    ]
    cy = 262
    for label, col in chips:
        cb = draw.textbbox((0, 0), label, font=chip_font)
        cw = (cb[2] - cb[0]) + 30
        draw.rounded_rectangle([42, cy, 42 + cw, cy + 36], radius=18, fill=(30, 41, 59, 235), outline=col, width=2)
        draw.text((57, cy + 8), label, font=chip_font, fill=(248, 250, 252, 255))
        cy += 46

    out_path = OUT_DIR / "feature-graphic-1024x500.png"
    canvas.convert("RGB").save(out_path, format="PNG", optimize=True)
    return out_path


def write_metadata_json() -> Path:
    metadata = {
        "packageName": "com.robertscreations.ellaworld",
        "defaultLanguage": "en-US",
        "title": "Ella's World: 3D Playgrounds",
        "shortDescription": "Invite-only 3D family playgrounds: fashion runway, sky obby, homes & voice!",
        "fullDescription": (
            "Ella's World is a private, invite-only 3D multiplayer creative playground built for "
            "families and invited real-life friends — with zero advertisements, zero third-party "
            "trackers, and complete Parent Admin controls.\n\n"
            "INVITE-ONLY FAMILY PLAYGROUNDS\n"
            "• Every playground is gated by Parent-approved STAR-XXXX friend invite codes or "
            "FAMILY-XXXX founder codes.\n"
            "• Parents control chat modes (Full Chat, Safe Quick-Chat, or Muted), live microphone "
            "permissions, building/trading permissions, bedtime curfews, and instant session revocation.\n"
            "• Cross-play between Android phones, tablets, and desktop web browsers at 20 Hz over "
            "native UDP + WebSocket sync.\n\n"
            "6 SIGNATURE ACTIVITIES IN ONE 3D WORLD\n"
            "• Dress-to-Impress Couture Runway: Style stylized 3D avatars with gowns, separates, "
            "glitter/satin fabrics, crowns, and accessories, then compete in timed catwalk shows!\n"
            "• Sky Obby & Pro Gauntlet: Race through bounce pads, laser gates, and moving platforms "
            "with live speedrun timers and Top-5 Playground leaderboards.\n"
            "• Claimable Homes & Voxel Building: Claim 1 of 6 neighborhood plots or prebuilt villas, "
            "decorate with interactive beds, sofas, and crystal lamps, and ring friends' doorbells.\n"
            "• Pets & Hoverboards: Hatch companion pets (including the Baby Crystal Dragon) and "
            "glide across Starlight Plaza on hoverboards.\n"
            "• Starlight Crafting Workshop & Crystal Cavern: Mine gems in the Crystal Cavern and "
            "craft wands, blades, and aurora lamps.\n"
            "• Shadow Rift Arena & Co-Op Dragon Boss: Team up with friends to battle the Obsidian "
            "Rift Dragon and dodge multi-ring shockwaves!\n\n"
            "PRIVACY FIRST\n"
            "• Zero ads, zero data brokers, zero loot-box monetization, and instant in-app or online "
            "account deletion at any time."
        ),
        "category": "GAME_ADVENTURE",
        "contactEmail": "robert@winwinhost.com",
        "contactWebsite": "https://robertscreations.com/ella-world/",
        "privacyPolicyUrl": "https://robertscreations.com/ella-world/privacy.html",
        "accountDeletionUrl": "https://robertscreations.com/ella-world/account-deletion.html",
        "releaseNotes": {
            "en-US": (
                "v1.0.1 (Build 2): Added Invite-Only Multi-Playground switcher, Dress-to-Impress "
                "Runway, 6 Claimable Homes, Co-Op Obsidian Dragon Boss, and instant in-app "
                "Privacy Policy & Self-Service Account Deletion controls."
            )
        },
        "assets": {
            "icon": "icon-512x512.png",
            "featureGraphic": "feature-graphic-1024x500.png",
            "phoneScreenshots": [
                "phone-1-starlight-plaza-1920x1080.png",
                "phone-2-dti-runway-1920x1080.png",
                "phone-3-homes-stargates-1920x1080.png",
                "phone-4-dragon-boss-arena-1920x1080.png",
            ],
            "sevenInchScreenshots": [
                "tablet7-1-starlight-plaza-1920x1200.png",
                "tablet7-2-dti-runway-1920x1200.png",
            ],
            "tenInchScreenshots": [
                "tablet10-1-homes-stargates-2560x1600.png",
                "tablet10-2-dragon-boss-arena-2560x1600.png",
            ],
        },
    }
    assert len(metadata["title"]) <= 30, f"Title too long: {len(metadata['title'])}"
    assert len(metadata["shortDescription"]) <= 80, f"Short desc too long: {len(metadata['shortDescription'])}"
    assert len(metadata["fullDescription"]) <= 4000, f"Full desc too long: {len(metadata['fullDescription'])}"

    out_path = OUT_DIR / "metadata.json"
    out_path.write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return out_path


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    scenes = []
    for idx in range(1, 5):
        p = RAW_DIR / f"raw_scene_{idx}.png"
        if not p.exists():
            raise FileNotFoundError(f"Missing raw 3D Godot render: {p}")
        scenes.append(Image.open(p).convert("RGB"))

    specs = [
        (
            scenes[0],
            "STARLIGHT PLAZA & SKY OBBY",
            "Explore, Climb & Hang Out Together",
            "Race rainbow Sky Obbies, glide on hoverboards & chat safely with invited friends",
            (56, 189, 248),
            "starlight-plaza",
        ),
        (
            scenes[1],
            "COUTURE FASHION RUNWAY",
            "Dress-to-Impress Catwalk Shows",
            "Mix glitter gowns, satin separates, crowns & pets — then vote 1 to 5 stars!",
            (244, 114, 182),
            "dti-runway",
        ),
        (
            scenes[2],
            "NEIGHBORHOOD HOMES",
            "Claim Plots & Co-Op Voxel Build",
            "Furnish villas with interactive beds, sofas & crystal lamps inside private worlds",
            (52, 211, 153),
            "homes-stargates",
        ),
        (
            scenes[3],
            "SHADOW RIFT BOSS ARENA",
            "Team Up vs. The Obsidian Dragon",
            "Jump shockwaves, battle Rift Golems & unlock legendary companion rewards!",
            (251, 146, 60),
            "dragon-boss-arena",
        ),
    ]

    generated: list[Path] = []
    generated.append(build_icon_512())
    generated.append(build_feature_graphic_1024x500(scenes[0], scenes[1]))

    # 4 Phone 16:9 Screenshots (1920 x 1080)
    for i, (raw_img, badge, title, sub, col, slug) in enumerate(specs, start=1):
        cropped = center_crop_resize(raw_img, 1920, 1080)
        final_img = add_screenshot_caption_bar(cropped, badge, title, sub, col)
        out_p = OUT_DIR / f"phone-{i}-{slug}-1920x1080.png"
        final_img.save(out_p, format="PNG", optimize=True)
        generated.append(out_p)

    # 2 7-inch Tablet 16:10 Screenshots (1920 x 1200)
    for i, spec_idx in enumerate([0, 1], start=1):
        raw_img, badge, title, sub, col, slug = specs[spec_idx]
        cropped = center_crop_resize(raw_img, 1920, 1200)
        final_img = add_screenshot_caption_bar(cropped, badge, title, sub, col)
        out_p = OUT_DIR / f"tablet7-{i}-{slug}-1920x1200.png"
        final_img.save(out_p, format="PNG", optimize=True)
        generated.append(out_p)

    # 2 10-inch Tablet 16:10 Screenshots (2560 x 1600)
    for i, spec_idx in enumerate([2, 3], start=1):
        raw_img, badge, title, sub, col, slug = specs[spec_idx]
        cropped = center_crop_resize(raw_img, 2560, 1600)
        final_img = add_screenshot_caption_bar(cropped, badge, title, sub, col)
        out_p = OUT_DIR / f"tablet10-{i}-{slug}-2560x1600.png"
        final_img.save(out_p, format="PNG", optimize=True)
        generated.append(out_p)

    meta_p = write_metadata_json()
    print(f"Generated {len(generated)} Play Store PNG assets + {meta_p.name}:")
    for gp in generated:
        with Image.open(gp) as im:
            print(f"  - {gp.name}: {im.size[0]}x{im.size[1]} ({im.mode}, {gp.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
