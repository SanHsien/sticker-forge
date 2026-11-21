from __future__ import annotations

import pytest
from PIL import Image

from sticker_forge.cleanup import parse_hex_color, remove_chroma_background
from sticker_forge.spec import (
    parse_chroma_hex,
    resolve_chroma_key,
    chroma_despill_strength,
    make_chroma_tune,
    resolve_chroma_tune,
)


def test_parse_hex_color_accepts_hash_prefix() -> None:
    assert parse_hex_color("#00ff80") == (0, 255, 128)


def test_remove_chroma_background_uses_corner_color_by_default() -> None:
    image = Image.new("RGBA", (3, 3), (0, 255, 0, 255))
    image.putpixel((1, 1), (255, 0, 0, 255))

    result = remove_chroma_background(image, tolerance=0)

    assert result.getpixel((0, 0)) == (0, 255, 0, 0)
    assert result.getpixel((1, 1)) == (255, 0, 0, 255)


def test_remove_chroma_background_uses_explicit_key_color() -> None:
    image = Image.new("RGBA", (2, 1), (255, 255, 255, 255))
    image.putpixel((1, 0), (0, 0, 255, 255))

    result = remove_chroma_background(image, key_color=(0, 0, 255), tolerance=0)

    assert result.getpixel((0, 0)) == (255, 255, 255, 255)
    assert result.getpixel((1, 0)) == (0, 0, 255, 0)


def test_remove_chroma_background_uses_named_magenta_key() -> None:
    image = Image.new("RGBA", (2, 1), (255, 0, 255, 255))
    image.putpixel((1, 0), (0, 0, 255, 255))

    result = remove_chroma_background(image, key_name="magenta")

    assert result.getpixel((0, 0)) == (255, 0, 255, 0)
    # Blue foreground next to a magenta key must stay blue, not be despilled to
    # black: it does not lean magenta, so despill must not touch it.
    assert result.getpixel((1, 0)) == (0, 0, 255, 255)


def test_remove_chroma_background_preserves_non_key_foreground() -> None:
    # Green key with opaque non-green foreground: red and blue patches must keep
    # their exact colour; only the green backdrop is removed.
    image = Image.new("RGBA", (3, 1), (0, 255, 0, 255))
    image.putpixel((1, 0), (200, 20, 20, 255))
    image.putpixel((2, 0), (20, 20, 200, 255))

    result = remove_chroma_background(image, key_name="green")

    assert result.getpixel((0, 0))[3] == 0
    assert result.getpixel((1, 0)) == (200, 20, 20, 255)
    assert result.getpixel((2, 0)) == (20, 20, 200, 255)


def test_continuous_mode_keys_impure_background_that_strict_keeps() -> None:
    # Muddy desaturated green fails the pure-key test, so strict mode keeps it
    # while continuous mode keys on score alone and removes it.
    image = Image.new("RGBA", (2, 1), (90, 140, 90, 255))
    image.putpixel((1, 0), (200, 30, 30, 255))

    strict = remove_chroma_background(image, key_name="green", tune="balanced")
    continuous = remove_chroma_background(image, key_name="green", tune="continuous")

    assert strict.getpixel((0, 0))[3] == 255
    assert continuous.getpixel((0, 0))[3] < 255
    # Neither mode may touch the red character.
    assert strict.getpixel((1, 0)) == (200, 30, 30, 255)
    assert continuous.getpixel((1, 0)) == (200, 30, 30, 255)


def test_source_alpha_is_composited_not_overwritten() -> None:
    # A half-transparent frame (e.g. an APNG cell) must never become more
    # opaque than it started.
    key = Image.new("RGBA", (1, 1), (0, 255, 0, 128))
    foreground = Image.new("RGBA", (1, 1), (200, 30, 30, 128))

    assert remove_chroma_background(key, key_name="green").getpixel((0, 0))[3] == 0
    assert (
        remove_chroma_background(foreground, key_name="green").getpixel((0, 0))[3] == 128
    )


def test_erode_removes_partial_alpha_fringe_touching_transparency() -> None:
    # (80, 120, 80) scores inside the aggressive soft..hard band, so it becomes
    # a partial-alpha fringe ring around the character.
    image = Image.new("RGBA", (9, 9), (0, 255, 0, 255))
    for y in range(3, 6):
        for x in range(3, 6):
            image.putpixel((x, y), (200, 30, 30, 255))
    ring = [(2, 3), (2, 4), (2, 5), (6, 3), (6, 4), (6, 5)]
    ring += [(3, 2), (4, 2), (5, 2), (3, 6), (4, 6), (5, 6)]
    for x, y in ring:
        image.putpixel((x, y), (80, 120, 80, 255))

    def fringe(img: Image.Image) -> int:
        return sum(1 for pixel in img.get_flattened_data() if 0 < pixel[3] < 255)

    kept = remove_chroma_background(
        image, key_name="green", tune=make_chroma_tune(erode=0, base="aggressive")
    )
    eroded = remove_chroma_background(image, key_name="green", tune="aggressive")

    assert fringe(kept) == len(ring)
    assert fringe(eroded) == 0
    # Erosion must not eat into the opaque character.
    assert eroded.getpixel((4, 4)) == (200, 30, 30, 255)


def test_conservative_custom_profile_softens_despill() -> None:
    assert chroma_despill_strength(resolve_chroma_tune("balanced")) == 1.0
    assert chroma_despill_strength(resolve_chroma_tune("continuous")) == 1.0
    # A custom profile tuned more conservatively than balanced despills gently.
    conservative = chroma_despill_strength(make_chroma_tune(min_key=85, dominance=2.1))
    assert 0 < conservative < 1.0
    # A looser-than-balanced custom profile still despills fully.
    assert chroma_despill_strength(make_chroma_tune(min_key=30, dominance=1.3)) == 1.0


def test_make_chroma_tune_rejects_invalid_values() -> None:
    with pytest.raises(ValueError):
        make_chroma_tune(hard=0.1, soft=0.4)
    with pytest.raises(ValueError):
        make_chroma_tune(erode=-1)
    with pytest.raises(ValueError):
        make_chroma_tune(mode="nonsense")


@pytest.mark.parametrize(
    ("key_name", "key_rgb", "foreground"),
    [
        ("blue", (0, 0, 255), (255, 0, 0, 255)),
        ("cyan", (0, 255, 255), (255, 0, 0, 255)),
        ("yellow", (255, 255, 0), (0, 0, 255, 255)),
        ("#FF8000", (255, 128, 0), (0, 0, 255, 255)),
    ],
)
def test_named_and_custom_keys_remove_background_and_keep_foreground(
    key_name: str, key_rgb: tuple[int, int, int], foreground: tuple[int, int, int, int]
) -> None:
    image = Image.new("RGBA", (2, 1), (*key_rgb, 255))
    image.putpixel((1, 0), foreground)

    result = remove_chroma_background(image, key_name=key_name)

    assert result.getpixel((0, 0))[3] == 0
    assert result.getpixel((1, 0)) == foreground


def test_new_keys_despill_edge_pixels_toward_other_channels() -> None:
    # A cyan-leaning edge pixel (g, b above r) must lose its key channels.
    image = Image.new("RGBA", (1, 1), (200, 230, 230, 255))

    red, green, blue, alpha = remove_chroma_background(
        image, key_name="cyan", tune="safe"
    ).getpixel((0, 0))

    assert alpha == 255
    assert (red, green, blue) == (200, 200, 200)


def test_green_and_magenta_results_are_unchanged_by_generalised_scoring() -> None:
    # Pinned outputs recorded from the pre-generalisation green/magenta code:
    # key pixel keyed, near-key pixel despilled, far foreground untouched.
    green = Image.new("RGBA", (3, 1), (0, 255, 0, 255))
    green.putpixel((1, 0), (100, 110, 100, 255))
    green.putpixel((2, 0), (200, 40, 40, 255))
    magenta = Image.new("RGBA", (3, 1), (255, 0, 255, 255))
    magenta.putpixel((1, 0), (200, 190, 200, 255))
    magenta.putpixel((2, 0), (20, 200, 20, 255))

    cleaned_green = remove_chroma_background(green, key_name="green")
    cleaned_magenta = remove_chroma_background(magenta, key_name="magenta")

    assert [cleaned_green.getpixel((x, 0)) for x in range(3)] == [
        (0, 255, 0, 0),
        (100, 100, 100, 255),
        (200, 40, 40, 255),
    ]
    assert [cleaned_magenta.getpixel((x, 0)) for x in range(3)] == [
        (255, 0, 255, 0),
        (190, 190, 190, 255),
        (20, 200, 20, 255),
    ]


@pytest.mark.parametrize("value", ["#3C0000", "#643700", "#64B464", "#FF7F00"])
def test_custom_key_that_would_not_self_key_under_every_preset_is_rejected(value: str) -> None:
    with pytest.raises(ValueError, match="not saturated"):
        resolve_chroma_key(value)


@pytest.mark.parametrize("value", ["#FF8000", "#00B7A8", "#FF0000"])
@pytest.mark.parametrize("tune", ["safe", "balanced", "aggressive", "continuous"])
def test_accepted_custom_key_removes_its_own_background_under_every_preset(
    value: str, tune: str
) -> None:
    rgb = resolve_chroma_key(value).rgb
    result = remove_chroma_background(Image.new("RGBA", (1, 1), (*rgb, 255)), key_name=value, tune=tune)

    assert result.getpixel((0, 0))[3] == 0


@pytest.mark.parametrize("value", ["#000000", "#FFFFFF", "#808080", "#C8C8C8"])
def test_custom_key_without_chroma_is_rejected(value: str) -> None:
    with pytest.raises(ValueError, match="no chroma"):
        resolve_chroma_key(value)


def test_custom_key_too_pale_or_malformed_is_rejected() -> None:
    with pytest.raises(ValueError, match="not saturated"):
        resolve_chroma_key("#FF9090")
    with pytest.raises(ValueError, match="RRGGBB"):
        resolve_chroma_key("#12345")


def test_custom_key_resolves_with_prompt_fields() -> None:
    key = resolve_chroma_key("#ff8000")

    assert key.hex == "#FF8000"
    assert key.rgb == (255, 128, 0)
    assert "#FF8000" in key.label


def test_unknown_plain_name_still_falls_back_to_green() -> None:
    assert resolve_chroma_key("nonsense").name == "green"


@pytest.mark.parametrize("value", ["-1-1-1", "#-1FF00", "#+0FF00", "# 0FF00", "#00FF0 ", "#0_FF00", "#00FF0G"])
def test_hex_colors_reject_signs_whitespace_and_separators(value: str) -> None:
    # int(x, 16) alone accepts "-1", " f" and "+f", which let "#-1FF00" through
    # as a custom key colour whose hex later landed in the prompt verbatim.
    with pytest.raises(ValueError):
        parse_hex_color(value)
    with pytest.raises(ValueError):
        parse_chroma_hex(value)
    if value.startswith("#"):
        with pytest.raises(ValueError):
            resolve_chroma_key(value)


def test_explicit_key_color_tolerance_is_a_colour_distance() -> None:
    # 2026-11-21 review: every tolerance test used tolerance=0, so a broken
    # distance threshold (e.g. always 0) went unnoticed.
    image = Image.new("RGBA", (3, 1), (0, 255, 0, 255))
    image.putpixel((1, 0), (10, 240, 10, 255))   # distance ~20.6: inside 32
    image.putpixel((2, 0), (30, 220, 30, 255))   # distance ~51.0: outside 32

    result = remove_chroma_background(image, key_color=(0, 255, 0), tolerance=32)

    assert result.getpixel((0, 0))[3] == 0
    assert result.getpixel((1, 0))[3] == 0
    assert result.getpixel((2, 0))[3] == 255
