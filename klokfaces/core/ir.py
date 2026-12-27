"""
Universal Watchface Intermediate Representation (KlokFaceIR).

Decouples watchface creative layers (static slices, rotating analog hands,
bitmap-font digital numbers, multi-frame state/progress widgets, and rotational
masks) from device-specific screen shapes, resolutions, and package compilers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional

from PIL import Image


class DataSource(str, Enum):
    """Canonical cross-platform telemetry & time data sources."""

    HOUR = "hour"
    MINUTE = "minute"
    SECOND = "second"
    DAY = "day"
    MONTH = "month"
    WEEKDAY = "weekday"          # 0=Sunday .. 6=Saturday
    BATTERY = "battery"          # 0..100
    BATTERY_PCT = "battery_pct"  # 0..100 ranged icon/bar
    STEPS = "steps"              # count
    STEPS_PCT = "steps_pct"      # 0..100 goal percentage
    HEART_RATE = "heart_rate"    # BPM
    CALORIES = "calories"        # kcal count
    CALORIES_PCT = "calories_pct"  # 0..100 goal percentage
    WEATHER_TEMP = "weather_temp"  # Celsius (signed)
    WEATHER_TYPE = "weather_type"  # condition index


class TextAlign(str, Enum):
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


@dataclass
class StaticLayer:
    """Positioned RGBA bitmap layer (dial background, slice, icon, separator)."""

    name: str
    x: int
    y: int
    image: Image.Image

    @property
    def width(self) -> int:
        return self.image.width

    @property
    def height(self) -> int:
        return self.image.height


@dataclass
class AnalogHandLayer:
    """Rotating analog clock hand (hour, minute, or second)."""

    name: str
    source: DataSource  # HOUR, MINUTE, or SECOND
    center_x: int       # screen rotation center X
    center_y: int       # screen rotation center Y
    pivot_x: int        # pivot offset inside hand image X
    pivot_y: int        # pivot offset inside hand image Y
    image: Image.Image
    max_value: int = 60
    max_degrees: int = 3600  # tenths of degree (3600 = 360°, 7200 = 720° for 24h)


@dataclass
class DigitalNumberLayer:
    """Bitmap-font numeric readout (0..9 glyphs + optional unit/suffix sprite)."""

    name: str
    source: DataSource
    x: int              # anchor X (left edge if LEFT, center X if CENTER, right X if RIGHT)
    y: int              # top Y
    digits: list[Image.Image]  # 10 RGBA glyph images for 0..9 (or 11 if minus sign included)
    max_digits: int = 2
    align: TextAlign = TextAlign.LEFT
    zero_pad: bool = True
    spacing: int = 0
    suffix_image: Optional[Image.Image] = None  # e.g. '%' or '°C'

    @property
    def glyph_width(self) -> int:
        return self.digits[0].width if self.digits else 0

    @property
    def glyph_height(self) -> int:
        return self.digits[0].height if self.digits else 0


@dataclass
class ImageListLayer:
    """Indexed or value-ranged multi-frame sprite (weekday, weather icon, progress bar/ring)."""

    name: str
    source: DataSource
    x: int
    y: int
    frames: list[Image.Image]
    values_ranges: list[int] = field(default_factory=list)  # upper-bound thresholds if non-empty

    @property
    def width(self) -> int:
        return self.frames[0].width if self.frames else 0

    @property
    def height(self) -> int:
        return self.frames[0].height if self.frames else 0


@dataclass
class RotationalMaskLayer:
    """Clockwise sweep rotational-mask layer (RMSS, e.g. 60-second perimeter fill)."""

    name: str
    source: DataSource
    x: int
    y: int
    foreground: Image.Image  # active/filled sweep ring
    background: Image.Image  # base/remaining ring
    pivot_x: int
    pivot_y: int
    max_value: int = 60
    max_degrees: int = 3600


Layer = StaticLayer | AnalogHandLayer | DigitalNumberLayer | ImageListLayer | RotationalMaskLayer


@dataclass
class KlokFaceIR:
    """Platform-independent watchface specification ready for layout & compilation."""

    slug: str
    face_id: str
    title: str
    lang: str = "en"
    category: str = "General"
    strap: str = "black"
    canvas_width: int = 320
    canvas_height: int = 360
    corner_radius: int = 54
    background_color: tuple[int, int, int, int] = (0, 0, 0, 255)
    layers: list[Layer] = field(default_factory=list)
    preview_image: Optional[Image.Image] = None
    mockup_image: Optional[Image.Image] = None
    source_path: Optional[Path] = None
    is_pixel_art: bool = False

    @property
    def has_analog_hands(self) -> bool:
        return any(isinstance(layer, AnalogHandLayer) for layer in self.layers)

    @property
    def has_digital_time(self) -> bool:
        return any(
            isinstance(layer, DigitalNumberLayer) and layer.source in (DataSource.HOUR, DataSource.MINUTE)
            for layer in self.layers
        )

    @property
    def data_sources_used(self) -> list[str]:
        seen: list[str] = []
        for layer in self.layers:
            src = getattr(layer, "source", None)
            if src is not None and src.value not in seen:
                seen.append(src.value)
        return seen
