from __future__ import annotations

import argparse
import ast
import re
import sys
from dataclasses import replace
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from .cleanup import parse_hex_color, remove_chroma_background
from .decorate import OUTLINE_STYLES, apply_outline_and_shadow
from .exporter import (
    LINE_ANIM_PACK_SIZES,
    LINE_EMOJI_MAX,
    LINE_EMOJI_MIN,
    LINE_MESSAGE_PACK_SIZES,
    LINE_PACK_SIZES,
    LINE_SCREEN_ANIM_PACK_SIZES,
    PLATFORM_SPECS,
    export_animated_zip,
    export_big_zip,
    export_effect_zip,
    export_emoji_zip,
    export_line_zip,
    export_message_zip,
    export_platform_zip,
    export_popup_zip,
    export_stickers_zip,
    validate_big_zip,
    validate_effect_zip,
    validate_emoji_zip,
    validate_line_zip,
    validate_popup_zip,
    validate_signal_zip,
)
from .prompts import PROMPT_PRESETS, normalize_locale, render_line_static_prompt
from .preview import build_pack_preview
from .spec import CHROMA_TUNE_NAMES
from .spec import CHROMA_KEYS, LINE_STATIC_SPEC, LINE_GRID_SPECS
from .spec import resolve_chroma_key
from .splitter import load_animated_frames, split_grid_file, split_grid_to_stickers

MESSAGES = {
    "zh-Hant": {
        "description": "本機 LINE 靜態貼圖包工具。",
        "lang_help": "介面語言。預設：zh-Hant",
        "prompt_help": "輸出 3x3 LINE 靜態貼圖 prompt",
        "preset_help": "套用主題預設包（填入角色／主題／語氣／文字等，可再用其他參數覆寫）",
        "split_help": "將 3x3 grid 切成 PNG cells",
        "cleanup_help": "用 chroma-key 移除單色背景",
        "export_help": "從 3x3 grid 匯出 LINE 靜態貼圖 ZIP",
        "big_help": "從 3x3 grid 匯出 LINE Big Stickers ZIP（396x660）",
        "stickers_help": "匯出 9 張 PNG-only 貼圖 ZIP",
        "platform_help": "匯出其他平台尺寸的貼圖 ZIP（Telegram/WhatsApp/Discord/Signal）",
        "emoji_help": "匯出 LINE 原創貼圖 emoji ZIP（8-40 張 × 180x180 ＋ 聊天縮圖）",
        "thumb_help": "聊天縮圖用選取中的第幾張（1-based）。預設：1",
        "emoji_validate_help": "以 LINE emoji 規格檢查 ZIP（而非貼圖）",
        "signal_validate_help": "以 Signal 貼圖素材包規格檢查 ZIP",
        "big_validate_help": "以 LINE Big Stickers 規格檢查 ZIP",
        "signal_emoji_help": "Signal 每張貼圖對應的 emoji；可填 1 個套用全部，或用逗號填每張一個。預設：🙂",
        "message_help": "匯出 LINE 訊息貼圖 ZIP（8/16/24 張，文字由發送者輸入）",
        "animated_help": "匯出 LINE 動態貼圖 ZIP（匯入 8/16/24 個動態 GIF/APNG，每個一張，5-20 影格）",
        "popup_help": "匯出 LINE pop-up stickers ZIP（靜態 grid + 8/16/24 個 480x480 APNG）",
        "effect_help": "匯出 LINE effect stickers ZIP（靜態 grid + 8/16/24 個 480x480 APNG）",
        "popup_validate_help": "以 LINE pop-up stickers 規格檢查 ZIP",
        "effect_validate_help": "以 LINE effect stickers 規格檢查 ZIP",
        "target_help": "目標平台",
        "preview_help": "預覽 3x3 grid 匯出狀態",
        "validate_help": "檢查 LINE 靜態貼圖 ZIP",
        "text_help": "重複輸入剛好 8 次",
        "action_help": "重複輸入剛好 8 次",
        "output_prompt_help": "將 UTF-8 prompt 寫入檔案",
        "select_help": "要匯出的格（8/16/24/32/40 張），1-based row-major 清單。多張 grid 時編號連續累加。預設：1,2,3,4,5,6,7,8",
        "main_help": "主圖用選取中的第幾張（1-based）。預設：1",
        "tab_help": "聊天室標籤用選取中的第幾張（1-based）。預設：1",
        "keep_background_help": "保留實心底色不去背（預設會去背，因為 LINE 要求透明背景）",
        "padding_help": "貼圖透明 padding，單位 px。預設：10",
        "ok": "OK",
        "preview_header": "idx file included size alpha line_size",
        "unknown_command": "未知指令",
    },
    "en": {
        "description": "Local LINE static sticker pack toolkit.",
        "lang_help": "Interface language. Default: zh-Hant",
        "prompt_help": "print the 3x3 LINE static sticker prompt",
        "preset_help": "apply a themed starter preset (fills character/theme/tone/texts; other flags still override)",
        "split_help": "split a 3x3 grid into PNG cells",
        "cleanup_help": "remove a solid background with chroma-key",
        "export_help": "export a LINE static sticker ZIP from a 3x3 grid",
        "big_help": "export a LINE Big Stickers ZIP from a 3x3 grid (396x660)",
        "stickers_help": "export all 9 stickers as a PNG-only ZIP",
        "platform_help": "export a sticker ZIP sized for another platform (Telegram/WhatsApp/Discord/Signal)",
        "target_help": "target platform",
        "emoji_help": "export a LINE custom emoji ZIP (8-40 x 180x180 + chat thumbnail)",
        "thumb_help": "which selected emoji is the chat thumbnail (1-based). Default: 1",
        "emoji_validate_help": "validate the ZIP as a LINE emoji set instead of stickers",
        "signal_validate_help": "validate the ZIP as a Signal sticker asset pack",
        "big_validate_help": "validate the ZIP as LINE Big Stickers",
        "signal_emoji_help": "Signal emoji assignment; pass one value for all stickers or comma-separated one per sticker. Default: 🙂",
        "message_help": "export a LINE message sticker ZIP (8/16/24, the sender types the text)",
        "animated_help": "export a LINE animated sticker ZIP (import 8/16/24 animated GIF/APNG files, one per sticker, 5-20 frames)",
        "popup_help": "export a LINE pop-up stickers ZIP (static grid + 8/16/24 480x480 APNG files)",
        "effect_help": "export a LINE effect stickers ZIP (static grid + 8/16/24 480x480 APNG files)",
        "popup_validate_help": "validate the ZIP as LINE pop-up stickers",
        "effect_validate_help": "validate the ZIP as LINE effect stickers",
        "preview_help": "preview export readiness for a 3x3 grid",
        "validate_help": "validate a LINE static sticker ZIP",
        "text_help": "repeat exactly 8 times",
        "action_help": "repeat exactly 8 times",
        "output_prompt_help": "write UTF-8 prompt text to a file",
        "select_help": "cells to export (8/16/24/32/40), 1-based row-major list; numbering continues across multiple grids. Default: 1,2,3,4,5,6,7,8",
        "main_help": "which selected sticker is the main image (1-based). Default: 1",
        "tab_help": "which selected sticker is the tab image (1-based). Default: 1",
        "keep_background_help": "keep the solid background instead of removing it (cleanup is on by default; LINE requires transparent backgrounds)",
        "padding_help": "transparent sticker padding in px. Default: 10",
        "ok": "OK",
        "preview_header": "idx file included size alpha line_size",
        "unknown_command": "unknown command",
    },
}


def _clean_sticker(image, args):
    """Remove the chroma background, then apply the optional white outline."""
    cleaned = remove_chroma_background(
        image, key_name=args.key_name, tune=args.tune
    )
    return apply_outline_and_shadow(cleaned, getattr(args, "outline", "none"))


def _chroma_key_arg(value: str) -> str:
    """argparse type: a named key colour, or a custom #RRGGBB that can work as one."""
    if value.startswith("#"):
        try:
            return resolve_chroma_key(value).hex
        except ValueError as exc:
            raise argparse.ArgumentTypeError(str(exc)) from None
    name = value.lower()
    if name not in CHROMA_KEYS:
        raise argparse.ArgumentTypeError(
            f"invalid key {value!r}: use {', '.join(CHROMA_KEYS)} or a #RRGGBB colour"
        )
    return name


def _parse_selection(value: str) -> list[int]:
    try:
        selected = [int(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("selection must be comma-separated numbers") from exc

    if len(selected) not in LINE_PACK_SIZES:
        allowed = " / ".join(str(size) for size in LINE_PACK_SIZES)
        raise argparse.ArgumentTypeError(f"selection must contain {allowed} cells")
    if any(index < 1 for index in selected):
        raise argparse.ArgumentTypeError("selection values must be 1 or greater")
    if len(set(selected)) != len(selected):
        raise argparse.ArgumentTypeError("selection values must not repeat")

    return selected


def _parse_message_selection(value: str) -> list[int]:
    try:
        selected = [int(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("selection must be comma-separated numbers") from exc

    if len(selected) not in LINE_MESSAGE_PACK_SIZES:
        allowed = " / ".join(str(size) for size in LINE_MESSAGE_PACK_SIZES)
        raise argparse.ArgumentTypeError(f"message selection must contain {allowed} cells")
    if any(index < 1 for index in selected):
        raise argparse.ArgumentTypeError("selection values must be 1 or greater")
    if len(set(selected)) != len(selected):
        raise argparse.ArgumentTypeError("selection values must not repeat")

    return selected


def _parse_emoji_selection(value: str) -> list[int]:
    try:
        selected = [int(item.strip()) for item in value.split(",") if item.strip()]
    except ValueError as exc:
        raise argparse.ArgumentTypeError("selection must be comma-separated numbers") from exc

    if not LINE_EMOJI_MIN <= len(selected) <= LINE_EMOJI_MAX:
        raise argparse.ArgumentTypeError(f"emoji selection must contain {LINE_EMOJI_MIN}-{LINE_EMOJI_MAX} cells")
    if any(index < 1 for index in selected):
        raise argparse.ArgumentTypeError("selection values must be 1 or greater")
    if len(set(selected)) != len(selected):
        raise argparse.ArgumentTypeError("selection values must not repeat")

    return selected


def _configure_windows_output() -> None:
    if sys.platform != "win32":
        return
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            reconfigure(errors="replace")


def _locale_from_argv(argv: list[str] | None) -> str:
    values = sys.argv[1:] if argv is None else argv
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--lang", choices=["zh-Hant", "en"], default="zh-Hant")
    args, _ = parser.parse_known_args(values)
    return normalize_locale(args.lang)


def _language_parent(locale: str) -> argparse.ArgumentParser:
    parent = argparse.ArgumentParser(add_help=False)
    parent.add_argument("--lang", choices=["zh-Hant", "en"], default=locale, help=MESSAGES[locale]["lang_help"])
    return parent


def build_parser(locale: str = "zh-Hant") -> argparse.ArgumentParser:
    locale = normalize_locale(locale)
    text = MESSAGES[locale]
    language_parent = _language_parent(locale)
    parser = argparse.ArgumentParser(
        prog="sticker-forge",
        description=text["description"],
        parents=[language_parent],
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    prompt = subparsers.add_parser("prompt", parents=[language_parent], help=text["prompt_help"])
    prompt.add_argument("--no-text", action="store_true")
    prompt.add_argument("--preset", choices=sorted(PROMPT_PRESETS["zh-Hant"]), help=text["preset_help"])
    prompt.add_argument("--character")
    prompt.add_argument("--theme")
    prompt.add_argument("--tone")
    prompt.add_argument("--style")
    prompt.add_argument("--language")
    prompt.add_argument("--text", action="append", dest="texts", help=text["text_help"])
    prompt.add_argument("--action", action="append", dest="actions", help=text["action_help"])
    prompt.add_argument("--chroma-key", type=_chroma_key_arg, metavar="KEY", default="green")
    prompt.add_argument("-o", "--output", type=Path, help=text["output_prompt_help"])

    split = subparsers.add_parser("split", parents=[language_parent], help=text["split_help"])
    split.add_argument("input", type=Path)
    split.add_argument("-o", "--output-dir", type=Path, required=True)
    split.add_argument("--grid", choices=tuple(LINE_GRID_SPECS), default="3x3")
    split.add_argument("--prefix", default="sticker")
    split.add_argument("--inset-ratio", type=float, default=0)

    cleanup = subparsers.add_parser("cleanup", parents=[language_parent], help=text["cleanup_help"])
    cleanup.add_argument("input", type=Path)
    cleanup.add_argument("-o", "--output", type=Path, required=True)
    cleanup.add_argument("--key-color", type=parse_hex_color)
    cleanup.add_argument("--chroma-key", type=_chroma_key_arg, metavar="KEY")
    cleanup.add_argument("--tolerance", type=int, default=32)
    cleanup.add_argument("--tune", choices=list(CHROMA_TUNE_NAMES), default="balanced")
    cleanup.add_argument("--outline", choices=list(OUTLINE_STYLES), default="none")

    export = subparsers.add_parser("export", parents=[language_parent], help=text["export_help"])
    export.add_argument("input", type=Path, nargs="+")
    export.add_argument("-o", "--output", type=Path, required=True)
    export.add_argument(
        "--select",
        type=_parse_selection,
        default=None,
        help=text["select_help"],
    )
    export.add_argument("--grid", choices=tuple(LINE_GRID_SPECS), default="3x3")
    export.add_argument("--main", type=int, default=1, help=text["main_help"])
    export.add_argument("--tab", type=int, default=1, help=text["tab_help"])
    export.add_argument("--title", default="sticker-forge pack")
    export.add_argument("--author", default="sticker-forge")
    export.add_argument("--keep-background", action="store_true", help=text["keep_background_help"])
    export.add_argument("--key-name", type=_chroma_key_arg, metavar="KEY", default="green")
    export.add_argument("--tune", choices=list(CHROMA_TUNE_NAMES), default="balanced")
    export.add_argument("--outline", choices=list(OUTLINE_STYLES), default="none")
    export.add_argument("--padding", type=int, default=LINE_STATIC_SPEC.sticker_padding, help=text["padding_help"])

    big = subparsers.add_parser("big", parents=[language_parent], help=text["big_help"])
    big.add_argument("input", type=Path, nargs="+")
    big.add_argument("-o", "--output", type=Path, required=True)
    big.add_argument(
        "--select",
        type=_parse_selection,
        default=_parse_selection("1,2,3,4,5,6,7,8"),
        help=text["select_help"],
    )
    big.add_argument("--main", type=int, default=1, help=text["main_help"])
    big.add_argument("--tab", type=int, default=1, help=text["tab_help"])
    big.add_argument("--title", default="sticker-forge big sticker pack")
    big.add_argument("--author", default="sticker-forge")
    big.add_argument("--keep-background", action="store_true", help=text["keep_background_help"])
    big.add_argument("--key-name", type=_chroma_key_arg, metavar="KEY", default="green")
    big.add_argument("--tune", choices=list(CHROMA_TUNE_NAMES), default="balanced")
    big.add_argument("--outline", choices=list(OUTLINE_STYLES), default="none")

    stickers = subparsers.add_parser("stickers", parents=[language_parent], help=text["stickers_help"])
    stickers.add_argument("input", type=Path)
    stickers.add_argument("-o", "--output", type=Path, required=True)
    stickers.add_argument("--keep-background", action="store_true", help=text["keep_background_help"])
    stickers.add_argument("--key-name", type=_chroma_key_arg, metavar="KEY", default="green")
    stickers.add_argument("--tune", choices=list(CHROMA_TUNE_NAMES), default="balanced")
    stickers.add_argument("--outline", choices=list(OUTLINE_STYLES), default="none")
    stickers.add_argument("--padding", type=int, default=LINE_STATIC_SPEC.sticker_padding, help=text["padding_help"])

    platform = subparsers.add_parser("platform", parents=[language_parent], help=text["platform_help"])
    platform.add_argument("input", type=Path)
    platform.add_argument("-o", "--output", type=Path, required=True)
    platform.add_argument("--target", choices=sorted(PLATFORM_SPECS), required=True, help=text["target_help"])
    platform.add_argument("--keep-background", action="store_true", help=text["keep_background_help"])
    platform.add_argument("--key-name", type=_chroma_key_arg, metavar="KEY", default="green")
    platform.add_argument("--tune", choices=list(CHROMA_TUNE_NAMES), default="balanced")
    platform.add_argument("--outline", choices=list(OUTLINE_STYLES), default="none")
    platform.add_argument("--title", default="sticker-forge pack")
    platform.add_argument("--author", default="sticker-forge")
    platform.add_argument("--emoji", default="🙂", help=text["signal_emoji_help"])

    emoji = subparsers.add_parser("emoji", parents=[language_parent], help=text["emoji_help"])
    emoji.add_argument("input", type=Path, nargs="+")
    emoji.add_argument("-o", "--output", type=Path, required=True)
    emoji.add_argument(
        "--select",
        type=_parse_emoji_selection,
        default=_parse_emoji_selection("1,2,3,4,5,6,7,8"),
        help=text["select_help"],
    )
    emoji.add_argument("--thumb", type=int, default=1, help=text["thumb_help"])
    emoji.add_argument("--keep-background", action="store_true", help=text["keep_background_help"])
    emoji.add_argument("--key-name", type=_chroma_key_arg, metavar="KEY", default="green")
    emoji.add_argument("--tune", choices=list(CHROMA_TUNE_NAMES), default="balanced")
    emoji.add_argument("--outline", choices=list(OUTLINE_STYLES), default="none")
    emoji.add_argument("--title", default="sticker-forge emoji")
    emoji.add_argument("--author", default="sticker-forge")

    message = subparsers.add_parser("message", parents=[language_parent], help=text["message_help"])
    message.add_argument("input", type=Path, nargs="+")
    message.add_argument("-o", "--output", type=Path, required=True)
    message.add_argument(
        "--select",
        type=_parse_message_selection,
        default=_parse_message_selection("1,2,3,4,5,6,7,8"),
        help=text["select_help"],
    )
    message.add_argument("--main", type=int, default=1, help=text["main_help"])
    message.add_argument("--tab", type=int, default=1, help=text["tab_help"])
    message.add_argument("--keep-background", action="store_true", help=text["keep_background_help"])
    message.add_argument("--key-name", type=_chroma_key_arg, metavar="KEY", default="green")
    message.add_argument("--tune", choices=list(CHROMA_TUNE_NAMES), default="balanced")
    message.add_argument("--outline", choices=list(OUTLINE_STYLES), default="none")
    message.add_argument("--title", default="sticker-forge message pack")
    message.add_argument("--author", default="sticker-forge")

    animated = subparsers.add_parser("animated", parents=[language_parent], help=text["animated_help"])
    animated.add_argument("input", type=Path, nargs="+")
    animated.add_argument("-o", "--output", type=Path, required=True)
    animated.add_argument("--main", type=int, default=1, help=text["main_help"])
    animated.add_argument("--tab", type=int, default=1, help=text["tab_help"])
    animated.add_argument("--keep-background", action="store_true", help=text["keep_background_help"])
    animated.add_argument("--key-name", type=_chroma_key_arg, metavar="KEY", default="green")
    animated.add_argument("--tune", choices=list(CHROMA_TUNE_NAMES), default="balanced")
    animated.add_argument("--outline", choices=list(OUTLINE_STYLES), default="none")
    animated.add_argument("--title", default="sticker-forge animated")
    animated.add_argument("--author", default="sticker-forge")

    popup = subparsers.add_parser("popup", parents=[language_parent], help=text["popup_help"])
    popup.add_argument("static_input", type=Path, nargs="+")
    popup.add_argument("-a", "--animation", type=Path, action="append", required=True)
    popup.add_argument("-o", "--output", type=Path, required=True)
    popup.add_argument(
        "--select",
        type=_parse_message_selection,
        default=_parse_message_selection("1,2,3,4,5,6,7,8"),
        help=text["select_help"],
    )
    popup.add_argument("--main", type=int, default=1, help=text["main_help"])
    popup.add_argument("--tab", type=int, default=1, help=text["tab_help"])
    popup.add_argument("--keep-background", action="store_true", help=text["keep_background_help"])
    popup.add_argument("--key-name", type=_chroma_key_arg, metavar="KEY", default="green")
    popup.add_argument("--tune", choices=list(CHROMA_TUNE_NAMES), default="balanced")
    popup.add_argument("--outline", choices=list(OUTLINE_STYLES), default="none")
    popup.add_argument("--title", default="sticker-forge pop-up")
    popup.add_argument("--author", default="sticker-forge")

    effect = subparsers.add_parser("effect", parents=[language_parent], help=text["effect_help"])
    effect.add_argument("static_input", type=Path, nargs="+")
    effect.add_argument("-a", "--animation", type=Path, action="append", required=True)
    effect.add_argument("-o", "--output", type=Path, required=True)
    effect.add_argument(
        "--select",
        type=_parse_message_selection,
        default=_parse_message_selection("1,2,3,4,5,6,7,8"),
        help=text["select_help"],
    )
    effect.add_argument("--main", type=int, default=1, help=text["main_help"])
    effect.add_argument("--tab", type=int, default=1, help=text["tab_help"])
    effect.add_argument("--keep-background", action="store_true", help=text["keep_background_help"])
    effect.add_argument("--key-name", type=_chroma_key_arg, metavar="KEY", default="green")
    effect.add_argument("--tune", choices=list(CHROMA_TUNE_NAMES), default="balanced")
    effect.add_argument("--outline", choices=list(OUTLINE_STYLES), default="none")
    effect.add_argument("--title", default="sticker-forge effect")
    effect.add_argument("--author", default="sticker-forge")

    preview = subparsers.add_parser("preview", parents=[language_parent], help=text["preview_help"])
    preview.add_argument("input", type=Path)
    preview.add_argument(
        "--select",
        type=_parse_selection,
        default=_parse_selection("1,2,3,4,5,6,7,8"),
        help=text["select_help"],
    )
    preview.add_argument("--keep-background", action="store_true", help=text["keep_background_help"])
    preview.add_argument("--key-name", type=_chroma_key_arg, metavar="KEY", default="green")
    preview.add_argument("--tune", choices=list(CHROMA_TUNE_NAMES), default="balanced")
    preview.add_argument("--outline", choices=list(OUTLINE_STYLES), default="none")
    preview.add_argument("--padding", type=int, default=LINE_STATIC_SPEC.sticker_padding, help=text["padding_help"])

    validate = subparsers.add_parser("validate", parents=[language_parent], help=text["validate_help"])
    validate.add_argument("zip", type=Path)
    validate.add_argument("--emoji", action="store_true", help=text["emoji_validate_help"])
    validate.add_argument("--signal", action="store_true", help=text["signal_validate_help"])
    validate.add_argument("--big", action="store_true", help=text["big_validate_help"])
    validate.add_argument("--popup", action="store_true", help=text["popup_validate_help"])
    validate.add_argument("--effect", action="store_true", help=text["effect_validate_help"])

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_windows_output()
    locale = _locale_from_argv(argv)
    parser = build_parser(locale)
    args = parser.parse_args(argv)
    locale = normalize_locale(args.lang)
    try:
        return _run_command(args, parser, locale)
    except FileNotFoundError as exc:
        _report_error(locale, "missing", exc.filename or str(exc))
    except UnidentifiedImageError as exc:
        _report_error(locale, "unreadable", _unreadable_path(exc) or _first_input(args) or str(exc))
    except ValueError as exc:
        # Image-level checks (grid too small, frame counts, sizes) raise ValueError with a readable message.
        _report_error(locale, "invalid", f"{_first_input(args) or ''}: {exc}".lstrip(": "))
    except OSError as exc:
        _report_error(locale, "io", f"{exc.filename or ''} ({exc.strerror or exc})".strip())
    return 1


_ERROR_MESSAGES = {
    "zh-Hant": {
        "prefix": "錯誤：",
        "missing": "找不到檔案：{}",
        "unreadable": "無法讀取圖片（檔案已損壞，或不是 PNG／GIF／APNG 等支援的圖片格式）：{}",
        "invalid": "無法處理：{}",
        "io": "無法讀寫檔案：{}",
    },
    "en": {
        "prefix": "error: ",
        "missing": "file not found: {}",
        "unreadable": "cannot read the image (damaged, or not a supported image such as PNG, GIF, APNG): {}",
        "invalid": "cannot process: {}",
        "io": "cannot read or write the file: {}",
    },
}


def _report_error(locale: str, kind: str, detail: str) -> None:
    messages = _ERROR_MESSAGES[locale]
    print(messages["prefix"] + messages[kind].format(detail), file=sys.stderr)


def _unreadable_path(exc: UnidentifiedImageError) -> str | None:
    """PIL puts the path in the message as a repr (`cannot identify image file 'C:\\\\x.png'`)."""
    match = re.search(r"cannot identify image file (['\"].*['\"])$", str(exc))
    if not match:
        return None
    try:
        value = ast.literal_eval(match.group(1))
    except (ValueError, SyntaxError):
        return None
    return value if isinstance(value, str) else None


def _first_input(args: argparse.Namespace) -> str | None:
    for name in ("input", "static_input", "animation", "zip"):
        value = getattr(args, name, None)
        if isinstance(value, list):
            value = value[0] if value else None
        if value is not None:
            return str(value)
    return None


def _run_command(args: argparse.Namespace, parser: argparse.ArgumentParser, locale: str) -> int:
    text = MESSAGES[locale]

    if args.command == "prompt":
        preset = PROMPT_PRESETS[locale].get(args.preset, {}) if args.preset else {}
        prompt_text = render_line_static_prompt(
            with_text=not args.no_text,
            locale=locale,
            character=args.character or preset.get("character"),
            theme=args.theme or preset.get("theme"),
            tone=args.tone or preset.get("tone"),
            style=args.style or preset.get("style"),
            language=args.language or preset.get("language"),
            texts=args.texts or preset.get("texts"),
            actions=args.actions or preset.get("actions"),
            chroma_key=args.chroma_key,
        )
        if args.output:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(prompt_text, encoding="utf-8")
            print(args.output)
        else:
            print(prompt_text, end="")
        return 0

    if args.command == "split":
        paths = split_grid_file(
            args.input,
            args.output_dir,
            rows=LINE_GRID_SPECS[args.grid].grid_rows,
            columns=LINE_GRID_SPECS[args.grid].grid_columns,
            prefix=args.prefix,
            inset_ratio=args.inset_ratio,
        )
        for path in paths:
            print(path)
        return 0

    if args.command == "cleanup":
        with Image.open(args.input) as image:
            output_image = remove_chroma_background(
                image,
                key_color=args.key_color,
                key_name=args.chroma_key,
                tolerance=args.tolerance,
                tune=args.tune,
            )
        output_image = apply_outline_and_shadow(output_image, args.outline)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        output_image.save(args.output)
        print(args.output)
        return 0

    if args.command == "export":
        spec = replace(LINE_GRID_SPECS[args.grid], sticker_padding=args.padding)
        if args.select is None:
            args.select = list(range(1, spec.sticker_count + 1))
        key = resolve_chroma_key(args.key_name)
        pool: list[Image.Image] = []
        for grid_path in args.input:
            with Image.open(grid_path) as image:
                pool.extend(split_grid_to_stickers(
                    image, spec=spec,
                    background=(0, 0, 0, 0) if args.grid == "4x4" else (*key.rgb, 255),
                ))
        if any(index > len(pool) for index in args.select):
            parser.error(
                f"--select values must be between 1 and {len(pool)} "
                f"({len(args.input)} grid(s) = {len(pool)} cells)"
            )
        selected = [pool[index - 1] for index in args.select]
        if not args.keep_background:
            selected = [
                _clean_sticker(sticker, args)
                for sticker in selected
            ]
        if not 1 <= args.main <= len(selected) or not 1 <= args.tab <= len(selected):
            parser.error(f"--main/--tab must be between 1 and {len(selected)}")
        output = export_line_zip(
            selected,
            args.output,
            title=args.title,
            author=args.author,
            main_index=args.main - 1,
            tab_index=args.tab - 1,
            spec=spec,
        )
        print(output)
        return 0

    if args.command == "big":
        key = resolve_chroma_key(args.key_name)
        pool: list[Image.Image] = []
        for grid_path in args.input:
            with Image.open(grid_path) as image:
                pool.extend(split_grid_to_stickers(image, background=(*key.rgb, 255)))
        if any(index > len(pool) for index in args.select):
            parser.error(
                f"--select values must be between 1 and {len(pool)} "
                f"({len(args.input)} grid(s) = {len(pool)} cells)"
            )
        selected = [pool[index - 1] for index in args.select]
        if not args.keep_background:
            selected = [
                _clean_sticker(sticker, args)
                for sticker in selected
            ]
        if not 1 <= args.main <= len(selected) or not 1 <= args.tab <= len(selected):
            parser.error(f"--main/--tab must be between 1 and {len(selected)}")
        output = export_big_zip(
            selected,
            args.output,
            title=args.title,
            author=args.author,
            main_index=args.main - 1,
            tab_index=args.tab - 1,
        )
        print(output)
        return 0

    if args.command == "stickers":
        spec = replace(LINE_STATIC_SPEC, sticker_padding=args.padding)
        with Image.open(args.input) as image:
            key = resolve_chroma_key(args.key_name)
            stickers = split_grid_to_stickers(image, spec=spec, background=(*key.rgb, 255))
        if not args.keep_background:
            stickers = [
                _clean_sticker(sticker, args)
                for sticker in stickers
            ]
        output = export_stickers_zip(stickers, args.output, spec=spec)
        print(output)
        return 0

    if args.command == "platform":
        with Image.open(args.input) as image:
            key = resolve_chroma_key(args.key_name)
            stickers = split_grid_to_stickers(image, background=(*key.rgb, 255))
        if not args.keep_background:
            stickers = [
                _clean_sticker(sticker, args)
                for sticker in stickers
            ]
        output = export_platform_zip(
            stickers,
            args.output,
            platform=args.target,
            title=args.title,
            author=args.author,
            emoji=args.emoji,
        )
        print(output)
        return 0

    if args.command == "emoji":
        key = resolve_chroma_key(args.key_name)
        pool: list[Image.Image] = []
        for grid_path in args.input:
            with Image.open(grid_path) as image:
                pool.extend(split_grid_to_stickers(image, background=(*key.rgb, 255)))
        if any(index > len(pool) for index in args.select):
            parser.error(
                f"--select values must be between 1 and {len(pool)} "
                f"({len(args.input)} grid(s) = {len(pool)} cells)"
            )
        selected = [pool[index - 1] for index in args.select]
        if not args.keep_background:
            selected = [
                _clean_sticker(sticker, args)
                for sticker in selected
            ]
        if not 1 <= args.thumb <= len(selected):
            parser.error(f"--thumb must be between 1 and {len(selected)}")
        output = export_emoji_zip(
            selected, args.output, thumb_index=args.thumb - 1, title=args.title, author=args.author
        )
        print(output)
        return 0

    if args.command == "message":
        key = resolve_chroma_key(args.key_name)
        pool: list[Image.Image] = []
        for grid_path in args.input:
            with Image.open(grid_path) as image:
                pool.extend(split_grid_to_stickers(image, background=(*key.rgb, 255)))
        if any(index > len(pool) for index in args.select):
            parser.error(
                f"--select values must be between 1 and {len(pool)} "
                f"({len(args.input)} grid(s) = {len(pool)} cells)"
            )
        selected = [pool[index - 1] for index in args.select]
        if not args.keep_background:
            selected = [
                _clean_sticker(sticker, args)
                for sticker in selected
            ]
        if not 1 <= args.main <= len(selected) or not 1 <= args.tab <= len(selected):
            parser.error(f"--main/--tab must be between 1 and {len(selected)}")
        output = export_message_zip(
            selected,
            args.output,
            title=args.title,
            author=args.author,
            main_index=args.main - 1,
            tab_index=args.tab - 1,
        )
        print(output)
        return 0

    if args.command == "animated":
        if len(args.input) not in LINE_ANIM_PACK_SIZES:
            allowed = " / ".join(str(size) for size in LINE_ANIM_PACK_SIZES)
            parser.error(f"animated packs need {allowed} files (one per sticker), got {len(args.input)}")
        sticker_frames: list[list[Image.Image]] = []
        durations_list: list[list[int]] = []
        for path in args.input:
            frames, frame_durations = load_animated_frames(path)
            if not args.keep_background:
                frames = [
                    _clean_sticker(frame, args)
                    for frame in frames
                ]
            sticker_frames.append(frames)
            durations_list.append(frame_durations)
        if not 1 <= args.main <= len(sticker_frames) or not 1 <= args.tab <= len(sticker_frames):
            parser.error(f"--main/--tab must be between 1 and {len(sticker_frames)}")
        output = export_animated_zip(
            sticker_frames,
            args.output,
            main_index=args.main - 1,
            tab_index=args.tab - 1,
            title=args.title,
            author=args.author,
            durations=durations_list,
        )
        print(output)
        return 0

    if args.command in {"popup", "effect"}:
        if len(args.animation) not in LINE_SCREEN_ANIM_PACK_SIZES:
            allowed = " / ".join(str(size) for size in LINE_SCREEN_ANIM_PACK_SIZES)
            parser.error(f"{args.command} packs need {allowed} animation files, got {len(args.animation)}")
        key = resolve_chroma_key(args.key_name)
        pool: list[Image.Image] = []
        for grid_path in args.static_input:
            with Image.open(grid_path) as image:
                pool.extend(split_grid_to_stickers(image, background=(*key.rgb, 255)))
        if any(index > len(pool) for index in args.select):
            parser.error(
                f"--select values must be between 1 and {len(pool)} "
                f"({len(args.static_input)} grid(s) = {len(pool)} cells)"
            )
        selected = [pool[index - 1] for index in args.select]
        if len(selected) != len(args.animation):
            parser.error(f"--select count ({len(selected)}) must match animation files ({len(args.animation)})")
        if not args.keep_background:
            selected = [
                _clean_sticker(sticker, args)
                for sticker in selected
            ]
        animation_frames: list[list[Image.Image]] = []
        durations_list: list[list[int]] = []
        for path in args.animation:
            frames, frame_durations = load_animated_frames(path)
            if not args.keep_background:
                frames = [
                    _clean_sticker(frame, args)
                    for frame in frames
                ]
            animation_frames.append(frames)
            durations_list.append(frame_durations)
        if not 1 <= args.main <= len(selected) or not 1 <= args.tab <= len(selected):
            parser.error(f"--main/--tab must be between 1 and {len(selected)}")
        exporter = export_popup_zip if args.command == "popup" else export_effect_zip
        output = exporter(
            selected,
            animation_frames,
            args.output,
            main_index=args.main - 1,
            tab_index=args.tab - 1,
            title=args.title,
            author=args.author,
            durations=durations_list,
        )
        print(output)
        return 0

    if args.command == "preview":
        spec = replace(LINE_STATIC_SPEC, sticker_padding=args.padding)
        with Image.open(args.input) as image:
            key = resolve_chroma_key(args.key_name)
            stickers = split_grid_to_stickers(image, spec=spec, background=(*key.rgb, 255))
        if not args.keep_background:
            stickers = [
                _clean_sticker(sticker, args)
                for sticker in stickers
            ]
        preview_data = build_pack_preview(stickers, selected=args.select, spec=spec)
        print(text["preview_header"])
        for item in preview_data.stickers:
            print(
                f"{item.index:02d} {item.filename} "
                f"{'yes' if item.included else 'no'} "
                f"{item.width}x{item.height} "
                f"{'yes' if item.has_alpha else 'no'} "
                f"{'yes' if item.is_line_size else 'no'}"
            )
        if preview_data.errors:
            for error in preview_data.errors:
                print(error)
            return 1
        return 0

    if args.command == "validate":
        modes = [args.emoji, args.signal, args.big, args.popup, args.effect]
        if sum(1 for mode in modes if mode) > 1:
            parser.error("--emoji, --signal, --big, --popup, and --effect cannot be used together")
        if args.emoji:
            errors = validate_emoji_zip(args.zip)
        elif args.signal:
            errors = validate_signal_zip(args.zip)
        elif args.big:
            errors = validate_big_zip(args.zip)
        elif args.popup:
            errors = validate_popup_zip(args.zip)
        elif args.effect:
            errors = validate_effect_zip(args.zip)
        else:
            errors = validate_line_zip(args.zip)
        if errors:
            for error in errors:
                print(error)
            return 1
        print(text["ok"])
        return 0

    parser.error(f"{text['unknown_command']}: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
