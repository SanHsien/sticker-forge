from __future__ import annotations

import functools
import json
import re
import zlib
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from typing import Sequence
from zipfile import ZIP_DEFLATED, BadZipFile, ZipFile

from PIL import Image
from PIL.Image import DecompressionBombError

from .content import measure_cell_content
from .spec import (
    LINE_BIG_SPEC, LINE_MAX_FILE_BYTES, LINE_STATIC_SPEC, LINEStickerSpec,
    MIN_VISIBLE_RATIO, MAX_SAFE_COVERAGE, MAX_LIGHT_NEUTRAL_RATIO,
)

ImageSource = Image.Image | str | Path


def _load_image(source: ImageSource) -> Image.Image:
    if isinstance(source, Image.Image):
        return source.convert("RGBA")

    with Image.open(source) as image:
        return image.convert("RGBA")


def fit_to_canvas(
    image: Image.Image,
    size: tuple[int, int],
    *,
    padding: int = 0,
    background: tuple[int, int, int, int] = (255, 255, 255, 0),
) -> Image.Image:
    """Resize an image into a transparent canvas without changing aspect ratio."""
    if padding < 0:
        raise ValueError("padding must be non-negative")

    target_width, target_height = size
    inner_width = target_width - padding * 2
    inner_height = target_height - padding * 2
    if inner_width <= 0 or inner_height <= 0:
        raise ValueError("padding is too large for target size")

    source = image.convert("RGBA")
    fitted = source.copy()
    fitted.thumbnail((inner_width, inner_height), Image.Resampling.LANCZOS)

    canvas = Image.new("RGBA", size, background)
    left = (target_width - fitted.width) // 2
    top = (target_height - fitted.height) // 2
    canvas.alpha_composite(fitted, (left, top))
    return canvas


def _png_bytes(image: Image.Image) -> bytes:
    buffer = BytesIO()
    image.save(buffer, format="PNG", optimize=True)
    return buffer.getvalue()


# Static-sticker pack sizes allowed by LINE Creators Market.
LINE_PACK_SIZES = (8, 16, 24, 32, 40)
# Message stickers accept fewer sizes and want no margin (LINE adds one).
LINE_MESSAGE_PACK_SIZES = (8, 16, 24)


def export_line_zip(
    stickers: Sequence[ImageSource],
    output_path: str | Path,
    *,
    title: str = "sticker-forge pack",
    author: str = "sticker-forge",
    main_index: int = 0,
    tab_index: int = 0,
    spec: LINEStickerSpec = LINE_STATIC_SPEC,
    pack_sizes: tuple[int, ...] = LINE_PACK_SIZES,
    readme: str | None = None,
) -> Path:
    """Export a LINE static sticker pack (8/16/24/32/40) plus main/tab previews."""
    count = len(stickers)
    if count not in pack_sizes:
        allowed = " / ".join(str(size) for size in pack_sizes)
        raise ValueError(f"LINE packs must have {allowed} stickers, got {count}")

    loaded = [_load_image(sticker) for sticker in stickers]
    if not 0 <= main_index < count or not 0 <= tab_index < count:
        raise ValueError("main_index and tab_index must point at a sticker in the pack")
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    resized_stickers = [
        fit_to_canvas(sticker, spec.sticker_size, padding=spec.sticker_padding) for sticker in loaded
    ]
    main_image = fit_to_canvas(loaded[main_index], spec.main_size, padding=spec.main_padding)
    tab_image = fit_to_canvas(loaded[tab_index], spec.tab_size, padding=spec.tab_padding)

    if readme is None:
        readme = (
            f"{title}\n"
            f"Author: {author}\n\n"
            "This ZIP was generated locally by sticker-forge.\n"
            f"It contains {count} static sticker images, main.png, and tab.png.\n"
            "Manual LINE Creators Market submission:\n"
            "1. Sign in at https://creator.line.me/zh-hant/.\n"
            "2. Create a new Sticker item.\n"
            "3. Fill sticker description, image edit, and sales information tabs.\n"
            f"4. Upload this ZIP, or upload main.png, tab.png, and 01.png-{count:02d}.png manually.\n"
            "5. Click the sales application button manually after all fields are complete.\n"
            "Review current LINE Creators Market rules before submission.\n"
        )

    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("main.png", _png_bytes(main_image))
        archive.writestr("tab.png", _png_bytes(tab_image))
        for index, sticker in enumerate(resized_stickers, start=1):
            archive.writestr(f"{index:02d}.png", _png_bytes(sticker))
        archive.writestr("README.txt", readme)

    return output


def export_message_zip(
    images: Sequence[ImageSource],
    output_path: str | Path,
    *,
    title: str = "sticker-forge message pack",
    author: str = "sticker-forge",
    main_index: int = 0,
    tab_index: int = 0,
) -> Path:
    """Export a LINE message sticker pack (8/16/24, no baked-in margin)."""
    count = len(images)
    spec = replace(LINE_STATIC_SPEC, sticker_padding=0)
    readme = (
        f"{title}\n"
        f"Author: {author}\n\n"
        "This ZIP was generated locally by sticker-forge (LINE message stickers).\n"
        f"It contains {count} message-sticker images (370x320 max), main.png (240x240),\n"
        "and tab.png (96x74). Message stickers let the sender type a short message onto\n"
        "the sticker; the text position and font are set in LINE's editor, not here.\n"
        "Manual LINE Creators Market submission:\n"
        "1. Sign in and create a new Message Sticker item.\n"
        "2. Choose 8, 16, or 24 stickers on the Manage Stickers page.\n"
        "3. Upload the images; LINE adds margins automatically, so none is baked in.\n"
        "4. Set the text position, font, and default message per sticker in LINE's editor.\n"
        "Review current LINE Creators Market message-sticker rules before submission.\n"
    )
    return export_line_zip(
        images,
        output_path,
        title=title,
        author=author,
        main_index=main_index,
        tab_index=tab_index,
        spec=spec,
        pack_sizes=LINE_MESSAGE_PACK_SIZES,
        readme=readme,
    )


def export_big_zip(
    images: Sequence[ImageSource],
    output_path: str | Path,
    *,
    title: str = "sticker-forge big sticker pack",
    author: str = "sticker-forge",
    main_index: int = 0,
    tab_index: int = 0,
) -> Path:
    """Export a LINE Big Sticker pack (8/16/24/32/40, 396x660 sticker canvas)."""
    count = len(images)
    readme = (
        f"{title}\n"
        f"Author: {author}\n\n"
        "This ZIP was generated locally by sticker-forge (LINE Big Stickers).\n"
        f"It contains {count} big-sticker images (396x660), main.png (240x240),\n"
        "and tab.png (96x74). LINE Big Sticker source images must fit the official\n"
        "80x524 minimum to 396x660 maximum range; this export uses a 396x660 canvas.\n"
        "Manual LINE Creators Market submission:\n"
        "1. Sign in and create a new Big Sticker item.\n"
        "2. Choose 8, 16, 24, 32, or 40 stickers on the Manage Stickers page.\n"
        "3. Upload this ZIP, or upload main.png, tab.png, and the numbered PNGs manually.\n"
        "Review current LINE Creators Market Big Sticker rules before submission.\n"
    )
    return export_line_zip(
        images,
        output_path,
        title=title,
        author=author,
        main_index=main_index,
        tab_index=tab_index,
        spec=LINE_BIG_SPEC,
        pack_sizes=LINE_PACK_SIZES,
        readme=readme,
    )


def export_stickers_zip(
    stickers: Sequence[ImageSource],
    output_path: str | Path,
    *,
    spec: LINEStickerSpec = LINE_STATIC_SPEC,
) -> Path:
    """Export numbered sticker PNGs without main/tab/README files."""
    if not stickers:
        raise ValueError("expected at least one sticker")

    loaded = [_load_image(sticker) for sticker in stickers]
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for index, sticker in enumerate(loaded, start=1):
            resized = fit_to_canvas(
                sticker,
                spec.sticker_size,
                padding=spec.sticker_padding,
            )
            archive.writestr(f"{index:02d}.png", _png_bytes(resized))

    return output


# Static-sticker specs for other chat platforms (all transparent PNG/WebP).
# References: sticker-convert, StampNyaa, each platform's creator docs.
PLATFORM_SPECS = {
    "telegram": {"size": (512, 512), "format": "PNG", "ext": "png", "tray": None},
    "whatsapp": {"size": (512, 512), "format": "WEBP", "ext": "webp", "tray": (96, 96)},
    "discord": {"size": (320, 320), "format": "PNG", "ext": "png", "tray": None},
    "signal": {"size": (512, 512), "format": "PNG", "ext": "png", "tray": None},
}
SIGNAL_MAX_STICKERS = 200
SIGNAL_DEFAULT_EMOJI = "🙂"


def _normalise_signal_emojis(count: int, emojis: Sequence[str] | str | None) -> list[str]:
    if emojis is None:
        values = [SIGNAL_DEFAULT_EMOJI]
    elif isinstance(emojis, str):
        values = [item.strip() for item in emojis.split(",") if item.strip()]
    else:
        values = [str(item).strip() for item in emojis if str(item).strip()]
    if not values:
        values = [SIGNAL_DEFAULT_EMOJI]
    if len(values) == 1:
        values *= count
    if len(values) != count:
        raise ValueError(f"Signal emoji list must contain 1 or {count} values")
    return values


def _signal_manifest(
    *,
    title: str,
    author: str,
    sticker_names: Sequence[str],
    emojis: Sequence[str],
    cover: str,
) -> str:
    manifest = {
        "title": title,
        "author": author,
        "cover": cover,
        "stickers": [
            {"file": name, "emoji": emoji}
            for name, emoji in zip(sticker_names, emojis, strict=True)
        ],
    }
    return json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"


def _encode_image(image: Image.Image, image_format: str) -> bytes:
    buffer = BytesIO()
    if image_format == "WEBP":
        image.save(buffer, format="WEBP", lossless=True)
    else:
        image.save(buffer, format=image_format, optimize=True)
    return buffer.getvalue()


def export_platform_zip(
    stickers: Sequence[ImageSource],
    output_path: str | Path,
    *,
    platform: str,
    title: str = "sticker-forge pack",
    author: str = "sticker-forge",
    emoji: Sequence[str] | str | None = None,
) -> Path:
    """Export stickers resized to another chat platform's sticker spec."""
    if platform not in PLATFORM_SPECS:
        raise ValueError(f"unknown platform: {platform}")
    if not stickers:
        raise ValueError("expected at least one sticker")
    if platform == "signal" and len(stickers) > SIGNAL_MAX_STICKERS:
        raise ValueError(f"Signal sticker packs support at most {SIGNAL_MAX_STICKERS} stickers")

    profile = PLATFORM_SPECS[platform]
    loaded = [_load_image(sticker) for sticker in stickers]
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        sticker_names = []
        for index, sticker in enumerate(loaded, start=1):
            fitted = fit_to_canvas(sticker, profile["size"])
            name = f"{index:02d}.{profile['ext']}"
            sticker_names.append(name)
            archive.writestr(name, _encode_image(fitted, profile["format"]))
        if profile["tray"]:
            tray = fit_to_canvas(loaded[0], profile["tray"])
            archive.writestr("tray.png", _png_bytes(tray))
        if platform == "signal":
            cover = fit_to_canvas(loaded[0], profile["size"])
            signal_emojis = _normalise_signal_emojis(len(loaded), emoji)
            archive.writestr("cover.png", _png_bytes(cover))
            archive.writestr(
                "signal_manifest.json",
                _signal_manifest(
                    title=title,
                    author=author,
                    sticker_names=sticker_names,
                    emojis=signal_emojis,
                    cover="cover.png",
                ),
            )
        archive.writestr(
            "README.txt",
            f"{title}\n"
            f"Author: {author}\n\n"
            f"{platform} sticker pack generated locally by sticker-forge.\n"
            f"Sticker size: {profile['size'][0]}x{profile['size'][1]} {profile['format']}.\n"
            + (
                "Signal notes: import the numbered files in Signal Desktop, use cover.png as the cover,\n"
                "and copy title/author/emoji assignments from signal_manifest.json.\n"
                if platform == "signal"
                else ""
            )
            + "Review the platform's current sticker rules before publishing.\n",
        )

    return output


# LINE custom emoji (Regular Emoji) spec, verified from
# https://creator.line.me/en/guideline/emoji/ and .../emoji/detail/ :
# 8-40 images at 180x180 PNG (transparent), filenames 001.png..0NN.png, plus a
# 96x74 chat thumbnail icon (uploaded separately in the LINE UI), ZIP < 20 MB.
LINE_EMOJI_SIZE = (180, 180)
LINE_EMOJI_THUMB_SIZE = (96, 74)
LINE_EMOJI_MIN = 8
LINE_EMOJI_MAX = 40


def export_emoji_zip(
    images: Sequence[ImageSource],
    output_path: str | Path,
    *,
    thumb_index: int = 0,
    title: str = "sticker-forge emoji",
    author: str = "sticker-forge",
) -> Path:
    """Export a LINE custom emoji set (8-40 x 180x180) plus a chat thumbnail."""
    count = len(images)
    if not LINE_EMOJI_MIN <= count <= LINE_EMOJI_MAX:
        raise ValueError(f"LINE emoji sets need {LINE_EMOJI_MIN}-{LINE_EMOJI_MAX} images, got {count}")

    loaded = [_load_image(image) for image in images]
    if not 0 <= thumb_index < count:
        raise ValueError("thumb_index must point at an emoji in the set")
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    resized = [fit_to_canvas(image, LINE_EMOJI_SIZE) for image in loaded]
    thumbnail = fit_to_canvas(loaded[thumb_index], LINE_EMOJI_THUMB_SIZE)

    readme = (
        f"{title}\n"
        f"Author: {author}\n\n"
        "This ZIP was generated locally by sticker-forge (LINE custom emoji).\n"
        f"It contains {count} emoji images (001.png-{count:03d}.png, 180x180) and\n"
        "chat-thumbnail.png (96x74).\n"
        "Manual LINE Creators Market submission:\n"
        "1. Sign in at https://creator.line.me/ and create a new Emoji item.\n"
        "2. Upload the numbered 001.png-... emoji images (as a ZIP of just those, or one by one).\n"
        "3. Upload chat-thumbnail.png in the Chat Thumbnail Icon field.\n"
        "4. Fill in the required text fields and apply for sale.\n"
        "Review current LINE Creators Market emoji rules before submission.\n"
    )

    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for index, image in enumerate(resized, start=1):
            archive.writestr(f"{index:03d}.png", _png_bytes(image))
        archive.writestr("chat-thumbnail.png", _png_bytes(thumbnail))
        archive.writestr("README.txt", readme)

    return output


# LINE animated sticker spec, verified from
# https://creator.line.me/en/guideline/animationsticker/ :
# 8/16/24 stickers, up to 320x270 APNG (5-20 frames, one side >= 270), an animated
# 240x240 APNG main image, a static 96x74 PNG tab, loops totalling <= 4 seconds.
LINE_ANIM_MAX_SIZE = (320, 270)
LINE_ANIM_MAIN_SIZE = (240, 240)
LINE_ANIM_TAB_SIZE = (96, 74)
LINE_ANIM_PACK_SIZES = (8, 16, 24)
LINE_ANIM_MIN_FRAMES = 5
LINE_ANIM_MAX_FRAMES = 20


def _fit_frames_within(frames: list[Image.Image], box: tuple[int, int]) -> list[Image.Image]:
    """Resize frames to a shared size filling box (keep aspect, up or down, no padding).

    LINE animated stickers must have one side at least 270px, so this scales up
    small cells as well as down, unlike ``thumbnail`` which only shrinks.
    """
    width, height = frames[0].size
    box_w, box_h = box
    scale = min(box_w / width, box_h / height)
    size = (max(1, round(width * scale)), max(1, round(height * scale)))
    return [frame.convert("RGBA").resize(size, Image.Resampling.LANCZOS) for frame in frames]


def _fit_durations_to_total(durations: Sequence[int], *, max_total_ms: int) -> list[int]:
    fitted = [max(20, int(duration)) for duration in durations]
    total = sum(fitted)
    if total <= max_total_ms:
        return fitted

    scale = max_total_ms / max(1, total)
    fitted = [max(20, round(duration * scale)) for duration in fitted]
    while sum(fitted) > max_total_ms:
        index = max(range(len(fitted)), key=fitted.__getitem__)
        if fitted[index] <= 20:
            break
        fitted[index] -= 1
    return fitted


def _apng_bytes(
    frames: list[Image.Image],
    durations: list[int],
    *,
    max_loops: int = 4,
    max_total_ms: int = 4000,
) -> bytes:
    # LINE limits loops by sticker type; pick a loop count that fits.
    durations = _fit_durations_to_total(durations, max_total_ms=max_total_ms)
    one_loop = max(1, sum(durations))
    loops = max(1, min(max_loops, max_total_ms // one_loop))
    buffer = BytesIO()
    frames[0].save(
        buffer,
        format="PNG",
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=loops,
        disposal=2,
    )
    return buffer.getvalue()


def _checked_apng_bytes(
    frames: list[Image.Image],
    durations: list[int],
    *,
    label: str,
    min_frames: int,
    **kwargs,
) -> bytes:
    """Encode an APNG, refusing a result Pillow shrank below the frame minimum.

    Pillow merges consecutive identical frames while saving, so a held pose can
    turn a 5-frame input into a 3-frame file that LINE rejects.
    """
    data = _apng_bytes(frames, durations, **kwargs)
    with Image.open(BytesIO(data)) as image:
        written = getattr(image, "n_frames", 1)
    if written < min_frames:
        raise ValueError(
            f"{label} has only {written} frame(s) after merging identical consecutive "
            f"frames, but LINE needs at least {min_frames}; make the held frames differ"
        )
    return data


def export_animated_zip(
    sticker_frames: Sequence[Sequence[Image.Image]],
    output_path: str | Path,
    *,
    main_index: int = 0,
    tab_index: int = 0,
    title: str = "sticker-forge animated",
    author: str = "sticker-forge",
    durations: Sequence[Sequence[int]] | None = None,
) -> Path:
    """Export a LINE animated sticker pack (8/16/24 APNG stickers + APNG main + PNG tab)."""
    count = len(sticker_frames)
    if count not in LINE_ANIM_PACK_SIZES:
        allowed = " / ".join(str(size) for size in LINE_ANIM_PACK_SIZES)
        raise ValueError(f"LINE animated packs must have {allowed} stickers, got {count}")
    for index, frames in enumerate(sticker_frames, start=1):
        if not LINE_ANIM_MIN_FRAMES <= len(frames) <= LINE_ANIM_MAX_FRAMES:
            raise ValueError(
                f"sticker {index} has {len(frames)} frames, expected "
                f"{LINE_ANIM_MIN_FRAMES}-{LINE_ANIM_MAX_FRAMES}"
            )
    if not 0 <= main_index < count or not 0 <= tab_index < count:
        raise ValueError("main_index and tab_index must point at a sticker in the pack")
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    def _durations_for(index: int, frames: Sequence[Image.Image]) -> list[int]:
        if durations and index < len(durations) and durations[index] and len(durations[index]) == len(frames):
            return [max(20, int(d)) for d in durations[index]]
        return [100] * len(frames)

    readme = (
        f"{title}\n"
        f"Author: {author}\n\n"
        "This ZIP was generated locally by sticker-forge (LINE animated stickers).\n"
        f"It contains {count} animated stickers (01.png-{count:02d}.png, APNG, up to 320x270),\n"
        "an animated main.png (240x240), and a static tab.png (96x74).\n"
        "Each APNG has 5-20 frames; LINE rejects APNGs whose frames are all identical.\n"
        "Manual LINE Creators Market submission:\n"
        "1. Sign in and create a new Animated Sticker item.\n"
        "2. Choose 8, 16, or 24 stickers on the Manage Stickers page.\n"
        "3. Upload the APNG images, main.png, and tab.png.\n"
        "Review current LINE Creators Market animated-sticker rules before submission.\n"
    )

    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        for index, frames in enumerate(sticker_frames):
            fitted = _fit_frames_within(list(frames), LINE_ANIM_MAX_SIZE)
            archive.writestr(
                f"{index + 1:02d}.png",
                _checked_apng_bytes(
                    fitted,
                    _durations_for(index, frames),
                    label=f"sticker {index + 1}",
                    min_frames=LINE_ANIM_MIN_FRAMES,
                ),
            )
        main_frames = [fit_to_canvas(frame, LINE_ANIM_MAIN_SIZE) for frame in sticker_frames[main_index]]
        archive.writestr(
            "main.png",
            _checked_apng_bytes(
                main_frames,
                _durations_for(main_index, sticker_frames[main_index]),
                label="main image",
                min_frames=LINE_ANIM_MIN_FRAMES,
            ),
        )
        tab_image = fit_to_canvas(sticker_frames[tab_index][0], LINE_ANIM_TAB_SIZE)
        archive.writestr("tab.png", _png_bytes(tab_image))
        archive.writestr("README.txt", readme)

    return output


# LINE pop-up/effect stickers share the same asset shape: 8/16/24 static
# stickers plus 480x480 APNG screen animations and an APNG main image.
LINE_SCREEN_ANIM_SIZE = (480, 480)
LINE_SCREEN_ANIM_PACK_SIZES = (8, 16, 24)
LINE_SCREEN_ANIM_MIN_FRAMES = 5
LINE_SCREEN_ANIM_MAX_FRAMES = 20
LINE_SCREEN_ANIM_MAX_BYTES = 1_000_000
LINE_SCREEN_ANIM_ZIP_MAX_BYTES = 60_000_000


def _fit_screen_frames(frames: Sequence[Image.Image]) -> list[Image.Image]:
    return [fit_to_canvas(frame, LINE_SCREEN_ANIM_SIZE, padding=0) for frame in frames]


def _validate_screen_animation_inputs(
    static_images: Sequence[ImageSource],
    screen_frames: Sequence[Sequence[Image.Image]],
    *,
    kind: str,
) -> None:
    count = len(static_images)
    if count not in LINE_SCREEN_ANIM_PACK_SIZES:
        allowed = " / ".join(str(size) for size in LINE_SCREEN_ANIM_PACK_SIZES)
        raise ValueError(f"LINE {kind} packs must have {allowed} stickers, got {count}")
    if len(screen_frames) != count:
        raise ValueError(f"LINE {kind} packs need {count} APNG animations, got {len(screen_frames)}")
    for index, frames in enumerate(screen_frames, start=1):
        if not LINE_SCREEN_ANIM_MIN_FRAMES <= len(frames) <= LINE_SCREEN_ANIM_MAX_FRAMES:
            raise ValueError(
                f"{kind} animation {index} has {len(frames)} frames, expected "
                f"{LINE_SCREEN_ANIM_MIN_FRAMES}-{LINE_SCREEN_ANIM_MAX_FRAMES}"
            )


def _export_screen_animation_zip(
    static_images: Sequence[ImageSource],
    screen_frames: Sequence[Sequence[Image.Image]],
    output_path: str | Path,
    *,
    kind: str,
    animation_prefix: str,
    main_index: int = 0,
    tab_index: int = 0,
    title: str,
    author: str,
    durations: Sequence[Sequence[int]] | None = None,
) -> Path:
    _validate_screen_animation_inputs(static_images, screen_frames, kind=kind)
    count = len(static_images)
    if not 0 <= main_index < count or not 0 <= tab_index < count:
        raise ValueError("main_index and tab_index must point at a sticker in the pack")
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    loaded_static = [_load_image(image) for image in static_images]
    static_spec = replace(LINE_STATIC_SPEC, sticker_padding=0)

    def _durations_for(index: int, frames: Sequence[Image.Image]) -> list[int]:
        if durations and index < len(durations) and durations[index] and len(durations[index]) == len(frames):
            return [max(20, int(d)) for d in durations[index]]
        return [100] * len(frames)

    readme = (
        f"{title}\n"
        f"Author: {author}\n\n"
        f"This ZIP was generated locally by sticker-forge (LINE {kind} stickers).\n"
        f"It contains {count} static sticker images (01.png-{count:02d}.png),\n"
        f"{count} screen APNG files ({animation_prefix}-01.png-{animation_prefix}-{count:02d}.png),\n"
        f"{animation_prefix}-main.png, main.png (240x240), and tab.png (96x74).\n"
        "Each screen APNG is exported on a 480x480 transparent canvas with 5-20 frames.\n"
        "Manual LINE Creators Market submission:\n"
        f"1. Sign in and create a new {kind.title()} Sticker item.\n"
        "2. Choose 8, 16, or 24 stickers on the Manage Stickers page.\n"
        "3. Upload the static sticker images, screen APNG images, main image, and tab icon.\n"
        "Review current LINE Creators Market rules before submission.\n"
    )

    with ZipFile(output, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("main.png", _png_bytes(fit_to_canvas(loaded_static[main_index], static_spec.main_size)))
        archive.writestr("tab.png", _png_bytes(fit_to_canvas(loaded_static[tab_index], static_spec.tab_size)))
        for index, image in enumerate(loaded_static, start=1):
            archive.writestr(
                f"{index:02d}.png",
                _png_bytes(fit_to_canvas(image, static_spec.sticker_size, padding=0)),
            )
        for index, frames in enumerate(screen_frames):
            fitted = _fit_screen_frames(frames)
            archive.writestr(
                f"{animation_prefix}-{index + 1:02d}.png",
                _checked_apng_bytes(
                    fitted,
                    _durations_for(index, frames),
                    label=f"{kind} animation {index + 1}",
                    min_frames=LINE_SCREEN_ANIM_MIN_FRAMES,
                    max_loops=3,
                    max_total_ms=3000,
                ),
            )
        main_frames = _fit_screen_frames(screen_frames[main_index])
        archive.writestr(
            f"{animation_prefix}-main.png",
            _checked_apng_bytes(
                main_frames,
                _durations_for(main_index, screen_frames[main_index]),
                label=f"{kind} main animation",
                min_frames=LINE_SCREEN_ANIM_MIN_FRAMES,
                max_loops=3,
                max_total_ms=3000,
            ),
        )
        archive.writestr("README.txt", readme)

    return output


def export_popup_zip(
    static_images: Sequence[ImageSource],
    popup_frames: Sequence[Sequence[Image.Image]],
    output_path: str | Path,
    *,
    main_index: int = 0,
    tab_index: int = 0,
    title: str = "sticker-forge pop-up",
    author: str = "sticker-forge",
    durations: Sequence[Sequence[int]] | None = None,
) -> Path:
    """Export a LINE pop-up sticker pack (static images + 480x480 APNG pop-ups)."""
    return _export_screen_animation_zip(
        static_images,
        popup_frames,
        output_path,
        kind="pop-up",
        animation_prefix="popup",
        main_index=main_index,
        tab_index=tab_index,
        title=title,
        author=author,
        durations=durations,
    )


def export_effect_zip(
    static_images: Sequence[ImageSource],
    effect_frames: Sequence[Sequence[Image.Image]],
    output_path: str | Path,
    *,
    main_index: int = 0,
    tab_index: int = 0,
    title: str = "sticker-forge effect",
    author: str = "sticker-forge",
    durations: Sequence[Sequence[int]] | None = None,
) -> Path:
    """Export a LINE effect sticker pack (static images + 480x480 APNG effects)."""
    return _export_screen_animation_zip(
        static_images,
        effect_frames,
        output_path,
        kind="effect",
        animation_prefix="effect",
        main_index=main_index,
        tab_index=tab_index,
        title=title,
        author=author,
        durations=durations,
    )


def _is_fully_opaque(image: Image.Image) -> bool:
    """True if the image has no transparent pixels (a solid background)."""
    if image.mode == "P":
        image = image.convert("RGBA")
    if "A" not in image.getbands():
        return True
    return image.getchannel("A").getextrema()[0] == 255


def _zip_validator(validate):
    """Report a missing, unreadable or non-ZIP file as a validation error instead of raising."""

    @functools.wraps(validate)
    def wrapper(*args, **kwargs) -> list[str]:
        try:
            return validate(*args, **kwargs)
        except (BadZipFile, zlib.error) as exc:
            return [f"not a valid ZIP file: {exc}"]
        except OSError as exc:
            return [f"cannot open ZIP file: {exc}"]

    return wrapper


def _read_image(
    archive: ZipFile,
    name: str,
    errors: list[str],
    *,
    data: bytes | None = None,
) -> Image.Image | None:
    """Open and decode a ZIP member, recording an error when it cannot be read or is not an image."""
    if data is None:
        try:
            data = archive.read(name)
        except (BadZipFile, zlib.error):
            errors.append(f"{name} is not a readable image")
            return None
    try:
        image = Image.open(BytesIO(data))
        image.load()
    except (OSError, ValueError, SyntaxError, DecompressionBombError):
        errors.append(f"{name} is not a readable image")
        return None
    return image


@_zip_validator
def validate_line_zip(
    zip_path: str | Path,
    *,
    spec: LINEStickerSpec = LINE_STATIC_SPEC,
) -> list[str]:
    """Return validation errors for a LINE static sticker ZIP (any valid pack size)."""
    errors: list[str] = []

    with ZipFile(zip_path) as archive:
        names = set(archive.namelist())
        sticker_names = sorted(name for name in names if re.fullmatch(r"\d{2}\.png", name))
        count = len(sticker_names)
        if count not in LINE_PACK_SIZES:
            allowed = ", ".join(str(size) for size in LINE_PACK_SIZES)
            errors.append(f"sticker count is {count}, expected one of {allowed}")
            count = max(count, spec.sticker_count)

        numbered = {f"{index:02d}.png" for index in range(1, count + 1)}
        required = {"main.png", "tab.png", "README.txt"} | numbered
        missing = sorted(required - names)
        if missing:
            errors.append(f"missing files: {', '.join(missing)}")

        extra_pngs = sorted(
            name for name in names - required if name.lower().endswith(".png")
        )
        if extra_pngs:
            errors.append(f"unexpected PNG files: {', '.join(extra_pngs)}")

        expected_sizes = {
            "main.png": spec.main_size,
            "tab.png": spec.tab_size,
            **{name: spec.sticker_size for name in numbered},
        }
        for name, size in expected_sizes.items():
            if name not in names:
                continue
            image = _read_image(archive, name, errors)
            if image is None:
                continue
            if image.size != size:
                errors.append(f"{name} size is {image.size[0]}x{image.size[1]}, expected {size[0]}x{size[1]}")
            if image.format != "PNG":
                errors.append(f"{name} is not PNG")
            if _is_fully_opaque(image):
                errors.append(f"{name} has no transparent background; LINE requires transparent stickers")
            file_size = archive.getinfo(name).file_size
            if spec.sticker_size == LINE_STATIC_SPEC.sticker_size and file_size > LINE_MAX_FILE_BYTES:
                errors.append(f"{name} is {file_size} bytes, over the 1 MB LINE limit per image")
            if name in numbered and spec.sticker_size == LINE_STATIC_SPEC.sticker_size:
                metrics = measure_cell_content(image)
                if metrics["visible_pixels"] < image.width * image.height * MIN_VISIBLE_RATIO:
                    errors.append(f"{name} is blank or has too little visible content")
                if metrics["safe_area_coverage"] >= MAX_SAFE_COVERAGE:
                    errors.append(f"{name} has a solid backdrop or fake transparency")
                if metrics["light_neutral_ratio"] >= MAX_LIGHT_NEUTRAL_RATIO:
                    errors.append(f"{name} is almost entirely light neutral content (possible fake transparency)")

    return errors


@_zip_validator
def validate_emoji_zip(zip_path: str | Path) -> list[str]:
    """Return validation errors for a LINE custom emoji ZIP."""
    errors: list[str] = []

    with ZipFile(zip_path) as archive:
        names = set(archive.namelist())
        emoji_names = sorted(name for name in names if re.fullmatch(r"\d{3}\.png", name))
        count = len(emoji_names)
        if not LINE_EMOJI_MIN <= count <= LINE_EMOJI_MAX:
            errors.append(f"emoji count is {count}, expected {LINE_EMOJI_MIN}-{LINE_EMOJI_MAX}")

        numbered = {f"{index:03d}.png" for index in range(1, count + 1)}
        missing = sorted(numbered - names)
        if missing:
            errors.append(f"missing emoji files: {', '.join(missing)}")

        for name in sorted(numbered & names):
            image = _read_image(archive, name, errors)
            if image is None:
                continue
            if image.size != LINE_EMOJI_SIZE:
                errors.append(f"{name} size is {image.size[0]}x{image.size[1]}, expected 180x180")
            if image.format != "PNG":
                errors.append(f"{name} is not PNG")
            if _is_fully_opaque(image):
                errors.append(f"{name} has no transparent background; LINE requires transparent emoji")

    return errors


def validate_big_zip(zip_path: str | Path) -> list[str]:
    """Return validation errors for a LINE Big Sticker ZIP."""
    return validate_line_zip(zip_path, spec=LINE_BIG_SPEC)


@_zip_validator
def _validate_screen_animation_zip(zip_path: str | Path, *, animation_prefix: str) -> list[str]:
    errors: list[str] = []

    with ZipFile(zip_path) as archive:
        names = set(archive.namelist())
        if archive.fp and Path(zip_path).stat().st_size > LINE_SCREEN_ANIM_ZIP_MAX_BYTES:
            errors.append("ZIP is larger than 60 MB")

        static_names = sorted(name for name in names if re.fullmatch(r"\d{2}\.png", name))
        animation_names = sorted(
            name for name in names if re.fullmatch(rf"{re.escape(animation_prefix)}-\d{{2}}\.png", name)
        )
        count = len(static_names)
        if count not in LINE_SCREEN_ANIM_PACK_SIZES:
            allowed = ", ".join(str(size) for size in LINE_SCREEN_ANIM_PACK_SIZES)
            errors.append(f"sticker count is {count}, expected one of {allowed}")
        if len(animation_names) != count:
            errors.append(f"{animation_prefix} APNG count is {len(animation_names)}, expected {count}")

        required = {"main.png", "tab.png", f"{animation_prefix}-main.png", "README.txt"}
        required |= {f"{index:02d}.png" for index in range(1, count + 1)}
        required |= {f"{animation_prefix}-{index:02d}.png" for index in range(1, count + 1)}
        missing = sorted(required - names)
        if missing:
            errors.append(f"missing files: {', '.join(missing)}")

        expected_sizes = {
            "main.png": LINE_STATIC_SPEC.main_size,
            "tab.png": LINE_STATIC_SPEC.tab_size,
            **{f"{index:02d}.png": LINE_STATIC_SPEC.sticker_size for index in range(1, count + 1)},
        }
        for name, size in expected_sizes.items():
            if name not in names:
                continue
            image = _read_image(archive, name, errors)
            if image is None:
                continue
            if image.size != size:
                errors.append(f"{name} size is {image.size[0]}x{image.size[1]}, expected {size[0]}x{size[1]}")
            if image.format != "PNG":
                errors.append(f"{name} is not PNG")
            if _is_fully_opaque(image):
                errors.append(f"{name} has no transparent background")

        for name in sorted({f"{animation_prefix}-main.png", *animation_names} & names):
            try:
                data = archive.read(name)
            except (BadZipFile, zlib.error):
                errors.append(f"{name} is not a readable image")
                continue
            if len(data) > LINE_SCREEN_ANIM_MAX_BYTES:
                errors.append(f"{name} is larger than 1 MB")
            image = _read_image(archive, name, errors, data=data)
            if image is None:
                continue
            if image.format != "PNG":
                errors.append(f"{name} is not PNG/APNG")
            width, height = image.size
            if width > 480 or height > 480:
                errors.append(f"{name} size is {width}x{height}, expected within 480x480")
            if width != 480 and height != 480:
                errors.append(f"{name} must have width or height exactly 480")
            if width == 480 and height < 320:
                errors.append(f"{name} height is {height}, expected at least 320 when width is 480")
            if height == 480 and width < 200:
                errors.append(f"{name} width is {width}, expected at least 200 when height is 480")
            frames = getattr(image, "n_frames", 1)
            if not LINE_SCREEN_ANIM_MIN_FRAMES <= frames <= LINE_SCREEN_ANIM_MAX_FRAMES:
                errors.append(
                    f"{name} has {frames} frames, expected "
                    f"{LINE_SCREEN_ANIM_MIN_FRAMES}-{LINE_SCREEN_ANIM_MAX_FRAMES}"
                )
            if _is_fully_opaque(image):
                errors.append(f"{name} has no transparent background")

        allowed = required
        extra_pngs = sorted(name for name in names - allowed if name.lower().endswith(".png"))
        if extra_pngs:
            errors.append(f"unexpected PNG files: {', '.join(extra_pngs)}")

    return errors


def validate_popup_zip(zip_path: str | Path) -> list[str]:
    """Return validation errors for a LINE pop-up sticker ZIP."""
    return _validate_screen_animation_zip(zip_path, animation_prefix="popup")


def validate_effect_zip(zip_path: str | Path) -> list[str]:
    """Return validation errors for a LINE effect sticker ZIP."""
    return _validate_screen_animation_zip(zip_path, animation_prefix="effect")


@_zip_validator
def validate_signal_zip(zip_path: str | Path) -> list[str]:
    """Return validation errors for a local Signal sticker ZIP."""
    errors: list[str] = []

    with ZipFile(zip_path) as archive:
        names = set(archive.namelist())
        required = {"README.txt", "cover.png", "signal_manifest.json"}
        missing = sorted(required - names)
        if missing:
            errors.append(f"missing files: {', '.join(missing)}")
            return errors

        try:
            manifest_bytes = archive.read("signal_manifest.json")
            manifest = json.loads(manifest_bytes.decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError, BadZipFile, zlib.error) as exc:
            errors.append(f"signal_manifest.json is invalid: {exc}")
            return errors

        if not isinstance(manifest, dict):
            errors.append("signal_manifest.json must be a JSON object")
            return errors

        title = str(manifest.get("title", "")).strip()
        author = str(manifest.get("author", "")).strip()
        cover_name = str(manifest.get("cover", "")).strip()
        stickers = manifest.get("stickers")
        if not title:
            errors.append("signal_manifest.json title is required")
        if not author:
            errors.append("signal_manifest.json author is required")
        if cover_name != "cover.png":
            errors.append("signal_manifest.json cover must be cover.png")
        if not isinstance(stickers, list) or not stickers:
            errors.append("signal_manifest.json stickers must be a non-empty list")
            stickers = []
        if len(stickers) > SIGNAL_MAX_STICKERS:
            errors.append(f"Signal sticker count is {len(stickers)}, expected at most {SIGNAL_MAX_STICKERS}")

        seen_files: set[str] = set()
        for index, item in enumerate(stickers, start=1):
            if not isinstance(item, dict):
                errors.append(f"sticker {index} metadata must be an object")
                continue
            filename = str(item.get("file", "")).strip()
            emoji = str(item.get("emoji", "")).strip()
            if not re.fullmatch(r"\d{2}\.(png|webp)", filename):
                errors.append(f"sticker {index} file name is invalid: {filename or '<empty>'}")
                continue
            if filename in seen_files:
                errors.append(f"duplicate sticker file in manifest: {filename}")
            seen_files.add(filename)
            if filename not in names:
                errors.append(f"manifest references missing file: {filename}")
                continue
            if not emoji:
                errors.append(f"{filename} emoji is required")
            image = _read_image(archive, filename, errors)
            if image is None:
                continue
            if image.size != PLATFORM_SPECS["signal"]["size"]:
                errors.append(f"{filename} size is {image.size[0]}x{image.size[1]}, expected 512x512")
            if image.format not in {"PNG", "WEBP"}:
                errors.append(f"{filename} must be PNG or WebP")
            if _is_fully_opaque(image):
                errors.append(f"{filename} has no transparent background")

        cover = _read_image(archive, "cover.png", errors)
        if cover is not None:
            if cover.size != PLATFORM_SPECS["signal"]["size"]:
                errors.append(f"cover.png size is {cover.size[0]}x{cover.size[1]}, expected 512x512")
            if cover.format != "PNG":
                errors.append("cover.png must be PNG")

        numbered_files = {name for name in names if re.fullmatch(r"\d{2}\.(png|webp)", name)}
        extras = sorted(numbered_files - seen_files)
        if extras:
            errors.append(f"numbered files not listed in signal_manifest.json: {', '.join(extras)}")

    return errors
