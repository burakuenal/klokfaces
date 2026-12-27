"""
Zero-Dependency Script Detection, Pure-Python Arabic Contextual Shaping + RTL Reordering,
and Cross-Platform Script-Aware Font Resolution for Klokfaces.

Handles:
  - Dominant script detection across Latin, Cyrillic, Greek, Japanese Kana, CJK, Hangul,
    Arabic, Hebrew, Devanagari, and Thai.
  - Arabic Presentation Forms-B (plus Persian/Urdu extensions and Lam-Alef ligatures)
    and visual RTL reordering whenever Pillow lacks `libraqm` (HarfBuzz/FriBiDi).
  - Cross-platform font candidate fallback (macOS -> Linux -> Windows) with variable
    font axis clamping (`Weight` / `Width`) and real `.notdef` glyph coverage checks.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFont, features

HAS_RAQM: bool = bool(features.check("raqm"))

# (isolated, final, initial, medial)
_ARABIC_FORMS: dict[str, tuple[str, str, str, str]] = {
    "\u0621": ("\uFE80", "\uFE80", "\uFE80", "\uFE80"),  # hamza (non-joining)
    "\u0622": ("\uFE81", "\uFE82", "\uFE81", "\uFE82"),  # alef madda
    "\u0623": ("\uFE83", "\uFE84", "\uFE83", "\uFE84"),  # alef hamza above
    "\u0624": ("\uFE85", "\uFE86", "\uFE85", "\uFE86"),  # waw hamza
    "\u0625": ("\uFE87", "\uFE88", "\uFE87", "\uFE88"),  # alef hamza below
    "\u0626": ("\uFE89", "\uFE8A", "\uFE8B", "\uFE8C"),  # yeh hamza
    "\u0627": ("\uFE8D", "\uFE8E", "\uFE8D", "\uFE8E"),  # alef
    "\u0628": ("\uFE8F", "\uFE90", "\uFE91", "\uFE92"),  # beh
    "\u0629": ("\uFE93", "\uFE94", "\uFE93", "\uFE94"),  # teh marbuta
    "\u062A": ("\uFE95", "\uFE96", "\uFE97", "\uFE98"),  # teh
    "\u062B": ("\uFE99", "\uFE9A", "\uFE9B", "\uFE9C"),  # theh
    "\u062C": ("\uFE9D", "\uFE9E", "\uFE9F", "\uFEA0"),  # jeem
    "\u062D": ("\uFEA1", "\uFEA2", "\uFEA3", "\uFEA4"),  # hah
    "\u062E": ("\uFEA5", "\uFEA6", "\uFEA7", "\uFEA8"),  # khah
    "\u062F": ("\uFEA9", "\uFEAA", "\uFEA9", "\uFEAA"),  # dal
    "\u0630": ("\uFEAB", "\uFEAC", "\uFEAB", "\uFEAC"),  # thal
    "\u0631": ("\uFEAD", "\uFEAE", "\uFEAD", "\uFEAE"),  # reh
    "\u0632": ("\uFEAF", "\uFEB0", "\uFEAF", "\uFEB0"),  # zain
    "\u0633": ("\uFEB1", "\uFEB2", "\uFEB3", "\uFEB4"),  # seen
    "\u0634": ("\uFEB5", "\uFEB6", "\uFEB7", "\uFEB8"),  # sheen
    "\u0635": ("\uFEB9", "\uFEBA", "\uFEBB", "\uFEBC"),  # sad
    "\u0636": ("\uFEBD", "\uFEBE", "\uFEBF", "\uFEC0"),  # dad
    "\u0637": ("\uFEC1", "\uFEC2", "\uFEC3", "\uFEC4"),  # tah
    "\u0638": ("\uFEC5", "\uFEC6", "\uFEC7", "\uFEC8"),  # zah
    "\u0639": ("\uFEC9", "\uFECA", "\uFECB", "\uFECC"),  # ain
    "\u063A": ("\uFECD", "\uFECE", "\uFECF", "\uFED0"),  # ghain
    "\u0640": ("\u0640", "\u0640", "\u0640", "\u0640"),  # tatweel
    "\u0641": ("\uFED1", "\uFED2", "\uFED3", "\uFED4"),  # feh
    "\u0642": ("\uFED5", "\uFED6", "\uFED7", "\uFED8"),  # qaf
    "\u0643": ("\uFED9", "\uFEDA", "\uFEDB", "\uFEDC"),  # kaf
    "\u0644": ("\uFEDD", "\uFEDE", "\uFEDF", "\uFEE0"),  # lam
    "\u0645": ("\uFEE1", "\uFEE2", "\uFEE3", "\uFEE4"),  # meem
    "\u0646": ("\uFEE5", "\uFEE6", "\uFEE7", "\uFEE8"),  # noon
    "\u0647": ("\uFEE9", "\uFEEA", "\uFEEB", "\uFEEC"),  # heh
    "\u0648": ("\uFEED", "\uFEEE", "\uFEED", "\uFEEE"),  # waw
    "\u0649": ("\uFEEF", "\uFEF0", "\uFEEF", "\uFEF0"),  # alef maksura
    "\u064A": ("\uFEF1", "\uFEF2", "\uFEF3", "\uFEF4"),  # yeh
    # Persian / Urdu extensions
    "\u067E": ("\uFB56", "\uFB57", "\uFB58", "\uFB59"),  # peh
    "\u0686": ("\uFB7A", "\uFB7B", "\uFB7C", "\uFB7D"),  # tcheh
    "\u0698": ("\uFB8A", "\uFB8B", "\uFB8A", "\uFB8B"),  # jeh
    "\u06A9": ("\uFB8E", "\uFB8F", "\uFB90", "\uFB91"),  # keheh
    "\u06AF": ("\uFB92", "\uFB93", "\uFB94", "\uFB95"),  # gaf
    "\u06CC": ("\uFBFC", "\uFBFD", "\uFBFE", "\uFBFF"),  # farsi yeh
}

# Right-only joining characters (join to preceding char, never to following char)
_ARABIC_RIGHT_JOINING: frozenset[str] = frozenset(
    "\u0622\u0623\u0624\u0625\u0627\u0629\u062F\u0630\u0631\u0632\u0648\u0649\u0698"
)

# Dual-joining characters (join to both preceding and following chars)
_ARABIC_DUAL_JOINING: frozenset[str] = frozenset(
    "\u0626\u0628\u062A\u062B\u062C\u062D\u062E\u0633\u0634\u0635\u0636"
    "\u0637\u0638\u0639\u063A\u0640\u0641\u0642\u0643\u0644\u0645\u0646"
    "\u0647\u064A\u067E\u0686\u06A9\u06AF\u06CC"
)

# Mandatory Lam + Alef ligatures -> (isolated, final)
_LAM_ALEF_LIGATURES: dict[str, tuple[str, str]] = {
    "\u0622": ("\uFEF5", "\uFEF6"),  # لأ -> madda
    "\u0623": ("\uFEF7", "\uFEF8"),  # لأ
    "\u0625": ("\uFEF9", "\uFEFA"),  # لإ
    "\u0627": ("\uFEFB", "\uFEFC"),  # لا
}

_ARABIC_TRANSPARENT: frozenset[str] = frozenset(
    [chr(cp) for cp in range(0x064B, 0x0660)] + ["\u0670"]
)


def _is_arabic_cp(cp: int) -> bool:
    return (
        0x0600 <= cp <= 0x06FF
        or 0x0750 <= cp <= 0x077F
        or 0x08A0 <= cp <= 0x08FF
        or 0xFB50 <= cp <= 0xFDFF
        or 0xFE70 <= cp <= 0xFEFF
    )


def _is_hebrew_cp(cp: int) -> bool:
    return 0x0590 <= cp <= 0x05FF


def _is_hangul_cp(cp: int) -> bool:
    return 0xAC00 <= cp <= 0xD7AF or 0x1100 <= cp <= 0x11FF or 0x3130 <= cp <= 0x318F


def _is_kana_cp(cp: int) -> bool:
    return 0x3040 <= cp <= 0x30FF or 0x31F0 <= cp <= 0x31FF


def _is_cjk_cp(cp: int) -> bool:
    return 0x4E00 <= cp <= 0x9FFF or 0x3400 <= cp <= 0x4DBF or 0xF900 <= cp <= 0xFAFF


def _is_thai_cp(cp: int) -> bool:
    return 0x0E00 <= cp <= 0x0E7F


def _is_devanagari_cp(cp: int) -> bool:
    return 0x0900 <= cp <= 0x097F


def _is_cyrillic_cp(cp: int) -> bool:
    return 0x0400 <= cp <= 0x04FF or 0x0500 <= cp <= 0x052F


def _is_greek_cp(cp: int) -> bool:
    return 0x0370 <= cp <= 0x03FF or 0x1F00 <= cp <= 0x1FFF


def detect_script(text: str) -> str:
    """Detect the dominant non-Latin script by priority order, falling back to 'latin'."""
    if not text:
        return "latin"
    found: set[str] = set()
    for ch in text:
        cp = ord(ch)
        if cp < 0x0370:
            continue
        if _is_arabic_cp(cp):
            return "arabic"
        if _is_hebrew_cp(cp):
            found.add("hebrew")
        elif _is_hangul_cp(cp):
            found.add("hangul")
        elif _is_kana_cp(cp):
            found.add("kana")
        elif _is_cjk_cp(cp):
            found.add("cjk")
        elif _is_thai_cp(cp):
            found.add("thai")
        elif _is_devanagari_cp(cp):
            found.add("devanagari")
        elif _is_cyrillic_cp(cp):
            found.add("cyrillic")
        elif _is_greek_cp(cp):
            found.add("greek")

    for script in ("hebrew", "hangul", "kana", "cjk", "thai", "devanagari", "cyrillic", "greek"):
        if script in found:
            return script
    return "latin"


def is_rtl_script(script: str) -> bool:
    return script in ("arabic", "hebrew")


def is_non_latin(text: str) -> bool:
    return detect_script(text) != "latin"


def _char_joins_left(ch: str) -> bool:
    return ch in _ARABIC_DUAL_JOINING


def _char_joins_right(ch: str) -> bool:
    return ch in _ARABIC_RIGHT_JOINING or ch in _ARABIC_DUAL_JOINING


def shape_arabic_presentation_forms(text: str) -> str:
    """Convert logical Arabic text to contextual Unicode Presentation Forms-B with Lam-Alef ligatures."""
    if not text:
        return text
    n = len(text)
    out: list[str] = []
    i = 0

    def prev_non_transparent(idx: int) -> Optional[str]:
        j = idx - 1
        while j >= 0 and text[j] in _ARABIC_TRANSPARENT:
            j -= 1
        return text[j] if j >= 0 else None

    def next_non_transparent(idx: int) -> Optional[str]:
        j = idx + 1
        while j < n and text[j] in _ARABIC_TRANSPARENT:
            j += 1
        return text[j] if j < n else None

    prev_was_ligature = False
    while i < n:
        ch = text[i]
        if ch in _ARABIC_TRANSPARENT:
            out.append(ch)
            i += 1
            continue

        # Check mandatory Lam + Alef ligature (skipping transparent marks between them)
        if ch == "\u0644":
            j = i + 1
            marks: list[str] = []
            while j < n and text[j] in _ARABIC_TRANSPARENT:
                marks.append(text[j])
                j += 1
            if j < n and text[j] in _LAM_ALEF_LIGATURES:
                p_ch = prev_non_transparent(i)
                connect_prev = (p_ch is not None) and (not prev_was_ligature) and _char_joins_left(p_ch)
                iso_lig, fin_lig = _LAM_ALEF_LIGATURES[text[j]]
                out.append(fin_lig if connect_prev else iso_lig)
                out.extend(marks)
                prev_was_ligature = True
                i = j + 1
                continue

        forms = _ARABIC_FORMS.get(ch)
        if forms is None:
            out.append(ch)
            prev_was_ligature = False
            i += 1
            continue

        p_ch = prev_non_transparent(i)
        n_ch = next_non_transparent(i)
        joins_prev = (p_ch is not None) and (not prev_was_ligature) and _char_joins_left(p_ch) and _char_joins_right(ch)
        joins_next = (n_ch is not None) and _char_joins_left(ch) and _char_joins_right(n_ch)

        if joins_prev and joins_next:
            out.append(forms[3])  # medial
        elif joins_prev:
            out.append(forms[1])  # final
        elif joins_next:
            out.append(forms[2])  # initial
        else:
            out.append(forms[0])  # isolated
        prev_was_ligature = False
        i += 1

    return "".join(out)


def _classify_bidi_char(ch: str) -> str:
    cp = ord(ch)
    if _is_arabic_cp(cp) or _is_hebrew_cp(cp):
        return "R"
    if ch.isalnum() or (cp >= 0x00C0 and not _is_arabic_cp(cp) and not _is_hebrew_cp(cp)):
        return "L"
    return "N"


def reorder_rtl_visual(text: str) -> str:
    """Reorder logical RTL (and mixed RTL+LTR) text into visual left-to-right drawing order."""
    if not text:
        return text
    if not any(_is_arabic_cp(ord(c)) or _is_hebrew_cp(ord(c)) for c in text):
        return text

    runs: list[tuple[str, str]] = []
    cur_kind = _classify_bidi_char(text[0])
    cur_chars: list[str] = [text[0]]
    for ch in text[1:]:
        kind = _classify_bidi_char(ch)
        if kind == cur_kind:
            cur_chars.append(ch)
        else:
            runs.append((cur_kind, "".join(cur_chars)))
            cur_kind = kind
            cur_chars = [ch]
    runs.append((cur_kind, "".join(cur_chars)))

    out_parts: list[str] = []
    for kind, chunk in reversed(runs):
        if kind == "R":
            out_parts.append(chunk[::-1])
        else:
            out_parts.append(chunk)
    return "".join(out_parts)


def shape_text(text: str) -> str:
    """Prepare text for PIL drawing (HarfBuzz/FriBiDi if `raqm` is available, else pure-Python RTL shaping)."""
    if not text or HAS_RAQM:
        return text
    script = detect_script(text)
    if script == "arabic":
        return reorder_rtl_visual(shape_arabic_presentation_forms(text))
    if script == "hebrew":
        return reorder_rtl_visual(text)
    return text


# (path, ttc_index, width_override_or_none, weight_override_or_none)
FontCandidate = tuple[str, int, Optional[int], Optional[int]]


def _font_candidates(
    script: str,
    style: str,
    weight: int,
    locale_code: Optional[str],
    width: Optional[int] = None,
) -> list[FontCandidate]:
    eff_script = script
    if eff_script == "cjk" and (locale_code or "").lower().startswith("ja"):
        eff_script = "kana"

    bold_w = max(550, min(900, int(weight)))
    block_w = 880

    if eff_script in ("latin", "cyrillic", "greek"):
        if style == "block":
            return [
                ("/System/Library/Fonts/SFNS.ttf", 0, 112 if width is None else int(width), block_w),
                ("/System/Library/Fonts/HelveticaNeue.ttc", 1, None, None),
                ("/System/Library/Fonts/Supplemental/Arial Bold.ttf", 0, None, None),
                ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0, None, None),
                ("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf", 0, None, None),
                ("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf", 0, None, None),
                ("/usr/share/fonts/truetype/freefont/FreeSansBold.ttf", 0, None, None),
                ("C:/Windows/Fonts/arialbd.ttf", 0, None, None),
                ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
            ]
        if style == "sans":
            is_bold = weight >= 550
            return [
                ("/System/Library/Fonts/SFNS.ttf", 0, width, int(weight)),
                ("/System/Library/Fonts/HelveticaNeue.ttc", 1 if is_bold else 0, None, None),
                ("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if is_bold else "/System/Library/Fonts/Supplemental/Arial.ttf", 0, None, None),
                ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if is_bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 0, None, None),
                ("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if is_bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", 0, None, None),
                ("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf" if is_bold else "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", 0, None, None),
                ("/usr/share/fonts/truetype/freefont/FreeSansBold.ttf" if is_bold else "/usr/share/fonts/truetype/freefont/FreeSans.ttf", 0, None, None),
                ("C:/Windows/Fonts/arialbd.ttf" if is_bold else "C:/Windows/Fonts/arial.ttf", 0, None, None),
                ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
            ]
        is_bold = weight >= 550
        return [
            ("/System/Library/Fonts/SFCompactRounded.ttf", 0, width, bold_w if is_bold else int(weight)),
            ("/System/Library/Fonts/SFNS.ttf", 0, width, int(weight)),
            ("/System/Library/Fonts/HelveticaNeue.ttc", 1 if is_bold else 0, None, None),
            ("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if is_bold else "/System/Library/Fonts/Supplemental/Arial.ttf", 0, None, None),
            ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if is_bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 0, None, None),
            ("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf" if is_bold else "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", 0, None, None),
            ("/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf" if is_bold else "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf", 0, None, None),
            ("/usr/share/fonts/truetype/freefont/FreeSansBold.ttf" if is_bold else "/usr/share/fonts/truetype/freefont/FreeSans.ttf", 0, None, None),
            ("C:/Windows/Fonts/arialbd.ttf" if is_bold else "C:/Windows/Fonts/arial.ttf", 0, None, None),
            ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
        ]

    if eff_script == "kana":
        if style == "block":
            return [
                ("/System/Library/Fonts/ヒラギノ角ゴシック W8.ttc", 0, None, None),
                ("/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc", 0, None, None),
                ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2, None, None),
                ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 0, None, None),
                ("C:/Windows/Fonts/meiryob.ttc", 0, None, None),
                ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
            ]
        return [
            ("/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc", 0, None, None),
            ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2, None, None),
            ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 0, None, None),
            ("C:/Windows/Fonts/meiryob.ttc", 0, None, None),
            ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
        ]

    if eff_script == "cjk":
        if style == "block":
            return [
                ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2, None, None),
                ("/System/Library/Fonts/ヒラギノ角ゴシック W8.ttc", 0, None, None),
                ("/System/Library/Fonts/STHeiti Medium.ttc", 1, None, None),
                ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 2, None, None),
                ("C:/Windows/Fonts/msyhbd.ttc", 0, None, None),
                ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
            ]
        return [
            ("/System/Library/Fonts/Hiragino Sans GB.ttc", 2, None, None),
            ("/System/Library/Fonts/STHeiti Medium.ttc", 1, None, None),
            ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 2, None, None),
            ("C:/Windows/Fonts/msyhbd.ttc", 0, None, None),
            ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
        ]

    if eff_script == "hangul":
        if style == "block":
            return [
                ("/System/Library/Fonts/AppleSDGothicNeo.ttc", 6, None, None),
                ("/System/Library/Fonts/AppleSDGothicNeo.ttc", 4, None, None),
                ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 1, None, None),
                ("C:/Windows/Fonts/malgunbd.ttf", 0, None, None),
                ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
            ]
        return [
            ("/System/Library/Fonts/AppleSDGothicNeo.ttc", 6 if weight >= 680 else 4, None, None),
            ("/System/Library/Fonts/AppleSDGothicNeo.ttc", 6, None, None),
            ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 1, None, None),
            ("C:/Windows/Fonts/malgunbd.ttf", 0, None, None),
            ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
        ]

    if eff_script == "arabic":
        if style == "block":
            return [
                ("/System/Library/Fonts/GeezaPro.ttc", 1, None, None),
                ("/System/Library/Fonts/SFArabic.ttf", 0, None, 860),
                ("/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf", 0, None, None),
                ("/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf", 0, None, None),
                ("/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf", 0, None, None),
                ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0, None, None),
                ("C:/Windows/Fonts/arialbd.ttf", 0, None, None),
                ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
            ]
        return [
            ("/System/Library/Fonts/SFArabicRounded.ttf", 0, None, max(500, min(900, int(weight)))),
            ("/System/Library/Fonts/GeezaPro.ttc", 1, None, None),
            ("/System/Library/Fonts/SFArabic.ttf", 0, None, int(weight)),
            ("/usr/share/fonts/truetype/noto/NotoSansArabic-Bold.ttf", 0, None, None),
            ("/usr/share/fonts/truetype/noto/NotoNaskhArabic-Bold.ttf", 0, None, None),
            ("/usr/share/fonts/truetype/noto/NotoNaskhArabic-Regular.ttf", 0, None, None),
            ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0, None, None),
            ("C:/Windows/Fonts/arialbd.ttf", 0, None, None),
            ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
        ]

    if eff_script == "hebrew":
        return [
            ("/System/Library/Fonts/SFHebrew.ttf", 0, None, max(500, min(900, int(weight))) if style == "block" else int(weight)),
            ("/usr/share/fonts/truetype/noto/NotoSansHebrew-Bold.ttf", 0, None, None),
            ("C:/Windows/Fonts/arialbd.ttf", 0, None, None),
            ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
        ]

    if eff_script == "devanagari":
        return [
            ("/System/Library/Fonts/Kohinoor.ttc", 3, None, None),
            ("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf", 0, None, None),
            ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
        ]

    if eff_script == "thai":
        return [
            ("/System/Library/Fonts/Thonburi.ttc", 1, None, None),
            ("/System/Library/Fonts/Thonburi.ttc", 0, None, None),
            ("/usr/share/fonts/truetype/noto/NotoSansThai-Bold.ttf", 0, None, None),
            ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
        ]

    return [
        ("/System/Library/Fonts/Supplemental/Arial Unicode.ttf", 0, None, None),
        ("/System/Library/Fonts/SFNS.ttf", 0, None, int(weight)),
    ]


@lru_cache(maxsize=256)
def _load_font_cached(
    path: str,
    index: int,
    size_px: int,
    width_val: Optional[int],
    weight_val: Optional[int],
) -> Optional[ImageFont.FreeTypeFont]:
    if not Path(path).is_file():
        return None
    try:
        font = ImageFont.truetype(path, max(6, int(size_px)), index=index)
    except OSError:
        return None

    if width_val is not None or weight_val is not None:
        try:
            axes = font.get_variation_axes()
        except (OSError, AttributeError):
            axes = None
        if axes:
            values: list[float] = []
            for ax in axes:
                name = ax.get("name", b"")
                mn = float(ax.get("minimum", 0))
                df = float(ax.get("default", 0))
                mx = float(ax.get("maximum", 1000))
                if name == b"Weight" and weight_val is not None:
                    values.append(max(mn, min(mx, float(weight_val))))
                elif name == b"Width" and width_val is not None:
                    values.append(max(mn, min(mx, float(width_val))))
                else:
                    values.append(df)
            try:
                font.set_variation_by_axes(values)
            except (OSError, ValueError):
                pass
    return font


@lru_cache(maxsize=4096)
def _font_has_glyph_cached(path: str, index: int, ch: str) -> bool:
    font = _load_font_cached(path, index, 24, None, None)
    if font is None:
        return False

    def _render_bytes(c: str) -> bytes:
        im = Image.new("L", (40, 40), 0)
        ImageDraw.Draw(im).text((6, 6), c, font=font, fill=255)
        return im.tobytes()

    return _render_bytes(ch) != _render_bytes("\uFFFF")


def _font_covers_text(path: str, index: int, text: str) -> bool:
    checked: set[str] = set()
    for ch in text:
        if ord(ch) < 128 or ch.isspace() or ch in checked:
            continue
        checked.add(ch)
        if not _font_has_glyph_cached(path, index, ch):
            return False
    return True


def resolve_font(
    text: str,
    size_px: float,
    *,
    style: str = "rounded",
    weight: int = 700,
    width: Optional[int] = None,
    locale_code: Optional[str] = None,
) -> ImageFont.FreeTypeFont:
    """Resolve the best available font covering `text` for the requested script and visual style."""
    sz = max(6, int(round(size_px)))
    script = detect_script(text)
    candidates = _font_candidates(script, style, weight, locale_code, width=width)
    first_loaded: Optional[ImageFont.FreeTypeFont] = None
    has_non_ascii = any(ord(c) >= 128 and not c.isspace() for c in text)

    for path, index, width_val, weight_val in candidates:
        font = _load_font_cached(path, index, sz, width_val, weight_val)
        if font is None:
            continue
        if first_loaded is None:
            first_loaded = font
        if not has_non_ascii or _font_covers_text(path, index, text):
            return font

    # Last-resort universal fallback font if specialized candidates missed a rare glyph
    uni_path = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
    uni = _load_font_cached(uni_path, 0, sz, None, None)
    if uni is not None and (not has_non_ascii or _font_covers_text(uni_path, 0, text)):
        return uni
    return first_loaded or ImageFont.load_default()
