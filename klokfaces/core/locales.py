"""
Zero-Dependency Multi-Language Presets & Custom Text Engine for Klokfaces.

Supports 15 built-in locales (`en`, `tr`, `de`, `fr`, `es`, `it`, `pt`, `nl`, `pl`,
`ru`, `el`, `ja`, `ko`, `zh`, `ar`) plus arbitrary user-supplied headers, weekday labels,
month names, and years across all 12 store-free smartwatch ecosystems via a thread/context-safe
`ContextVar` override — keeping default EN/TR output 100% unchanged.
"""

from __future__ import annotations

import datetime
import re
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Iterator, Optional, Sequence

from klokfaces.core.text_shaping import detect_script

_CONTINUOUS_WORD_SCRIPTS = frozenset(("arabic", "hebrew", "devanagari", "thai"))


def clip_drum_word(word: str) -> str:
    """Clip drum words to 4 chars for block-column scripts or 10 chars for cursive/continuous scripts."""
    cleaned = word.strip()
    limit = 10 if detect_script(cleaned) in _CONTINUOUS_WORD_SCRIPTS else 4
    return cleaned[:limit]


def mon_to_sun_to_fw_dow(mon_to_sun: Sequence[str]) -> tuple[str, ...]:
    """Convert user-facing Monday..Sunday labels (7 items) to firmware 0=Sunday..6=Saturday order."""
    if len(mon_to_sun) != 7:
        raise ValueError(f"Expected 7 weekday labels (Mon..Sun), got {len(mon_to_sun)}")
    return (mon_to_sun[6],) + tuple(mon_to_sun[:6])


def fw_dow_to_mon_to_sun(sun_to_sat: Sequence[str]) -> tuple[str, ...]:
    """Convert firmware 0=Sunday..6=Saturday labels (7 items) to Monday..Sunday display order."""
    if len(sun_to_sat) != 7:
        raise ValueError(f"Expected 7 weekday labels (Sun..Sat), got {len(sun_to_sat)}")
    return tuple(sun_to_sat[1:]) + (sun_to_sat[0],)


def upper_preserve_tr(text: str, lang_code: str = "en") -> str:
    """Uppercase text cleanly, mapping lowercase 'i' to 'İ' only for Turkish locale."""
    if lang_code == "tr":
        text = text.replace("i", "İ").replace("ı", "I")
    return text.upper()


@dataclass(frozen=True)
class LocalePreset:
    code: str
    name: str
    drum_header: str
    drum_weekdays: tuple[str, ...]      # 0=Sunday .. 6=Saturday
    calendar_months: tuple[str, ...]    # 12 items (index 0 = January .. index 11 = December)
    calendar_weekdays: tuple[str, ...]  # 7 items (Monday .. Sunday)
    short_weekdays: tuple[str, ...]     # 7 items (firmware 0=Sunday .. 6=Saturday)
    short_months: tuple[str, ...]       # 12 items (Jan..Dec)
    weather_labels: tuple[str, ...]     # 7 items for codes [0, 1, 2, 4, 8, 15, 18]
    hud_units: tuple[str, str, str, str]  # (steps, battery, energy, kcal)


BUILTIN_LOCALES: dict[str, LocalePreset] = {
    "en": LocalePreset(
        code="en",
        name="English",
        drum_header="TIME",
        drum_weekdays=("SUND", "MOND", "TUES", "WEDS", "THUR", "FRID", "SATU"),
        calendar_months=(
            "January", "February", "March", "April", "May", "June",
            "July", "August", "September", "October", "November", "December",
        ),
        calendar_weekdays=("Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"),
        short_weekdays=("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"),
        short_months=("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"),
        weather_labels=("Clear", "Partly Cloudy", "Cloudy", "Storm", "Rainy", "Snowy", "Foggy"),
        hud_units=("steps", "Battery", "Energy", "kcal"),
    ),
    "tr": LocalePreset(
        code="tr",
        name="Türkçe",
        drum_header="SAAT",
        drum_weekdays=("PAZR", "PAZT", "SALI", "ÇARŞ", "PERŞ", "CUMA", "CMRT"),
        calendar_months=(
            "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
            "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık",
        ),
        calendar_weekdays=("Pt", "Sa", "Ça", "Pe", "Cu", "Ct", "Pz"),
        short_weekdays=("Paz", "Pzt", "Sal", "Çar", "Per", "Cum", "Cmt"),
        short_months=("Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"),
        weather_labels=("Açık", "Az Bulutlu", "Bulutlu", "Fırtına", "Yağmurlu", "Karlı", "Sisli"),
        hud_units=("adım", "Pil", "Kalori", "kcal"),
    ),
    "de": LocalePreset(
        code="de",
        name="Deutsch",
        drum_header="ZEIT",
        drum_weekdays=("SONN", "MONT", "DIEN", "MITT", "DONN", "FREI", "SAMS"),
        calendar_months=(
            "Januar", "Februar", "März", "April", "Mai", "Juni",
            "Juli", "August", "September", "Oktober", "November", "Dezember",
        ),
        calendar_weekdays=("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"),
        short_weekdays=("So", "Mo", "Di", "Mi", "Do", "Fr", "Sa"),
        short_months=("Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"),
        weather_labels=("Klar", "Heiter", "Bewölkt", "Sturm", "Regen", "Schnee", "Nebel"),
        hud_units=("Schritte", "Akku", "Energie", "kcal"),
    ),
    "fr": LocalePreset(
        code="fr",
        name="Français",
        drum_header="HEUR",
        drum_weekdays=("DIMA", "LUND", "MARD", "MERC", "JEUD", "VEND", "SAME"),
        calendar_months=(
            "Janvier", "Février", "Mars", "Avril", "Mai", "Juin",
            "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre",
        ),
        calendar_weekdays=("Lu", "Ma", "Me", "Je", "Ve", "Sa", "Di"),
        short_weekdays=("Dim", "Lun", "Mar", "Mer", "Jeu", "Ven", "Sam"),
        short_months=("Jan", "Fév", "Mar", "Avr", "Mai", "Jui", "Jul", "Aoû", "Sep", "Oct", "Nov", "Déc"),
        weather_labels=("Clair", "Nuageux", "Couvert", "Orage", "Pluie", "Neige", "Brouillard"),
        hud_units=("pas", "Batterie", "Énergie", "kcal"),
    ),
    "es": LocalePreset(
        code="es",
        name="Español",
        drum_header="HORA",
        drum_weekdays=("DOMI", "LUNE", "MART", "MIÉR", "JUEV", "VIER", "SÁBA"),
        calendar_months=(
            "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
            "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
        ),
        calendar_weekdays=("Lu", "Ma", "Mi", "Ju", "Vi", "Sá", "Do"),
        short_weekdays=("Dom", "Lun", "Mar", "Mié", "Jue", "Vie", "Sáb"),
        short_months=("Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"),
        weather_labels=("Despejado", "Nuboso", "Nublado", "Tormenta", "Lluvia", "Nieve", "Niebla"),
        hud_units=("pasos", "Batería", "Energía", "kcal"),
    ),
    "it": LocalePreset(
        code="it",
        name="Italiano",
        drum_header="ORAR",
        drum_weekdays=("DOME", "LUNE", "MART", "MERC", "GIOV", "VENE", "SABA"),
        calendar_months=(
            "Gennaio", "Febbraio", "Marzo", "Aprile", "Maggio", "Giugno",
            "Luglio", "Agosto", "Settembre", "Ottobre", "Novembre", "Dicembre",
        ),
        calendar_weekdays=("Lu", "Ma", "Me", "Gi", "Ve", "Sa", "Do"),
        short_weekdays=("Dom", "Lun", "Mar", "Mer", "Gio", "Ven", "Sab"),
        short_months=("Gen", "Feb", "Mar", "Apr", "Mag", "Giu", "Lug", "Ago", "Set", "Ott", "Nov", "Dic"),
        weather_labels=("Sereno", "Variabile", "Nuvoloso", "Tempesta", "Pioggia", "Neve", "Nebbia"),
        hud_units=("passi", "Batteria", "Energia", "kcal"),
    ),
    "pt": LocalePreset(
        code="pt",
        name="Português",
        drum_header="HORA",
        drum_weekdays=("DOMI", "SEGU", "TERÇ", "QUAR", "QUIN", "SEXT", "SÁBA"),
        calendar_months=(
            "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
            "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
        ),
        calendar_weekdays=("Se", "Te", "Qa", "Qi", "Sx", "Sá", "Do"),
        short_weekdays=("Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb"),
        short_months=("Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez"),
        weather_labels=("Limpo", "Nublado", "Encoberto", "Trovoada", "Chuva", "Neve", "Nevoeiro"),
        hud_units=("passos", "Bateria", "Energia", "kcal"),
    ),
    "nl": LocalePreset(
        code="nl",
        name="Nederlands",
        drum_header="TIJD",
        drum_weekdays=("ZOND", "MAAN", "DINS", "WOEN", "DOND", "VRIJ", "ZATE"),
        calendar_months=(
            "Januari", "Februari", "Maart", "April", "Mei", "Juni",
            "Juli", "Augustus", "September", "Oktober", "November", "December",
        ),
        calendar_weekdays=("Ma", "Di", "Wo", "Do", "Vr", "Za", "Zo"),
        short_weekdays=("Zo", "Ma", "Di", "Wo", "Do", "Vr", "Za"),
        short_months=("Jan", "Feb", "Mrt", "Apr", "Mei", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dec"),
        weather_labels=("Helder", "Licht Bewolkt", "Bewolkt", "Storm", "Regen", "Sneeuw", "Mist"),
        hud_units=("stappen", "Batterij", "Energie", "kcal"),
    ),
    "pl": LocalePreset(
        code="pl",
        name="Polski",
        drum_header="CZAS",
        drum_weekdays=("NIED", "PONI", "WTOR", "ŚROD", "CZWA", "PIĄT", "SOBO"),
        calendar_months=(
            "Styczeń", "Luty", "Marzec", "Kwiecień", "Maj", "Czerwiec",
            "Lipiec", "Sierpień", "Wrzesień", "Październik", "Listopad", "Grudzień",
        ),
        calendar_weekdays=("Pn", "Wt", "Śr", "Cz", "Pt", "So", "Nd"),
        short_weekdays=("Nd", "Pn", "Wt", "Śr", "Cz", "Pt", "So"),
        short_months=("Sty", "Lut", "Mar", "Kwi", "Maj", "Cze", "Lip", "Sie", "Wrz", "Paź", "Lis", "Gru"),
        weather_labels=("Bezchmurnie", "Częściowo", "Pochmurno", "Burza", "Deszcz", "Śnieg", "Mgła"),
        hud_units=("kroki", "Bateria", "Energia", "kcal"),
    ),
    "ru": LocalePreset(
        code="ru",
        name="Русский",
        drum_header="ЧАС",
        drum_weekdays=("ВОСК", "ПОНЕ", "ВТОР", "СРЕД", "ЧЕТВ", "ПЯТН", "СУББ"),
        calendar_months=(
            "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
            "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
        ),
        calendar_weekdays=("Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"),
        short_weekdays=("Вс", "Пн", "Вт", "Ср", "Чт", "Пт", "Сб"),
        short_months=("Янв", "Фев", "Мар", "Апр", "Май", "Июн", "Июл", "Авг", "Сен", "Окт", "Ноя", "Дек"),
        weather_labels=("Ясно", "Облачно", "Пасмурно", "Гроза", "Дождь", "Снег", "Туман"),
        hud_units=("шагов", "Заряд", "Энергия", "ккал"),
    ),
    "el": LocalePreset(
        code="el",
        name="Ελληνικά",
        drum_header="ΩΡΑ",
        drum_weekdays=("ΚΥΡΙ", "ΔΕΥΤ", "ΤΡΙΤ", "ΤΕΤΑ", "ΠΕΜΠ", "ΠΑΡΑ", "ΣΑΒΒ"),
        calendar_months=(
            "Ιανουάριος", "Φεβρουάριος", "Μάρτιος", "Απρίλιος", "Μάιος", "Ιούνιος",
            "Ιούλιος", "Αύγουστος", "Σεπτέμβριος", "Οκτώβριος", "Νοέμβριος", "Δεκέμβριος",
        ),
        calendar_weekdays=("Δε", "Τρ", "Τε", "Πε", "Πα", "Σα", "Κυ"),
        short_weekdays=("Κυρ", "Δευ", "Τρι", "Τετ", "Πεμ", "Παρ", "Σαβ"),
        short_months=("Ιαν", "Φεβ", "Μαρ", "Απρ", "Μαϊ", "Ιουν", "Ιουλ", "Αυγ", "Σεπ", "Οκτ", "Νοε", "Δεκ"),
        weather_labels=("Αίθριος", "Λίγα Σύννεφα", "Συννεφιά", "Καταιγίδα", "Βροχή", "Χιόνι", "Ομίχλη"),
        hud_units=("βήματα", "Μπαταρία", "Ενέργεια", "kcal"),
    ),
    "ja": LocalePreset(
        code="ja",
        name="日本語",
        drum_header="時刻",
        drum_weekdays=("日曜", "月曜", "火曜", "水曜", "木曜", "金曜", "土曜"),
        calendar_months=(
            "1月", "2月", "3月", "4月", "5月", "6月",
            "7月", "8月", "9月", "10月", "11月", "12月",
        ),
        calendar_weekdays=("月", "火", "水", "木", "金", "土", "日"),
        short_weekdays=("日", "月", "火", "水", "木", "金", "土"),
        short_months=("1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"),
        weather_labels=("晴れ", "薄曇り", "曇り", "雷雨", "雨", "雪", "霧"),
        hud_units=("歩", "電池", "消費", "kcal"),
    ),
    "ko": LocalePreset(
        code="ko",
        name="한국어",
        drum_header="시간",
        drum_weekdays=("일요일", "월요일", "화요일", "수요일", "목요일", "금요일", "토요일"),
        calendar_months=(
            "1월", "2월", "3월", "4월", "5월", "6月",
            "7월", "8월", "9월", "10월", "11월", "12월",
        ),
        calendar_weekdays=("월", "화", "수", "목", "금", "토", "일"),
        short_weekdays=("일", "월", "화", "수", "목", "금", "토"),
        short_months=("1월", "2월", "3월", "4월", "5월", "6월", "7월", "8월", "9월", "10월", "11월", "12월"),
        weather_labels=("맑음", "구름조금", "흐림", "뇌우", "비", "눈", "안개"),
        hud_units=("걸음", "배터리", "칼로리", "kcal"),
    ),
    "zh": LocalePreset(
        code="zh",
        name="中文",
        drum_header="时间",
        drum_weekdays=("周日", "周一", "周二", "周三", "周四", "周五", "周六"),
        calendar_months=(
            "一月", "二月", "三月", "四月", "五月", "六月",
            "七月", "八月", "九月", "十月", "十一月", "十二月",
        ),
        calendar_weekdays=("一", "二", "三", "四", "五", "六", "日"),
        short_weekdays=("周日", "周一", "周二", "周三", "周四", "周五", "周六"),
        short_months=("1月", "2月", "3月", "4月", "5月", "6月", "7月", "8月", "9月", "10月", "11月", "12月"),
        weather_labels=("晴朗", "多云", "阴天", "雷暴", "有雨", "降雪", "有雾"),
        hud_units=("步", "电量", "热量", "千卡"),
    ),
    "ar": LocalePreset(
        code="ar",
        name="العربية",
        drum_header="الوقت",
        drum_weekdays=("الأحد", "الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت"),
        calendar_months=(
            "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
            "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
        ),
        calendar_weekdays=("ن", "ث", "ر", "خ", "ج", "س", "ح"),
        short_weekdays=("الأحد", "الإثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت"),
        short_months=("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"),
        weather_labels=("صافي", "غائم جزئياً", "غائم", "عاصفة", "ممطر", "مثلج", "ضباب"),
        hud_units=("خطوة", "البطارية", "الطاقة", "سعرة"),
    ),
}

LOCALE_ORDER: tuple[str, ...] = (
    "en", "tr", "de", "fr", "es", "it", "pt", "nl", "pl",
    "ru", "el", "ja", "ko", "zh", "ar",
)


@dataclass(frozen=True)
class LocaleCustomization:
    code: str = "en"
    drum_header: Optional[str] = None
    drum_weekdays: Optional[tuple[str, ...]] = None        # 0=Sunday .. 6=Saturday
    calendar_months: Optional[tuple[str, ...]] = None      # 12 names (Jan..Dec)
    calendar_month_override: Optional[str] = None
    calendar_weekdays: Optional[tuple[str, ...]] = None    # 7 names (Mon..Sun)
    short_weekdays: Optional[tuple[str, ...]] = None       # 7 names (0=Sunday .. 6=Saturday)
    short_months: Optional[tuple[str, ...]] = None         # 12 names (Jan..Dec)
    weather_labels: Optional[tuple[str, ...]] = None       # 7 names ([0,1,2,4,8,15,18])
    year: Optional[int] = None
    month: Optional[int] = None

    def has_text_overrides(self) -> bool:
        return any(
            v is not None
            for v in (
                self.drum_header,
                self.drum_weekdays,
                self.calendar_months,
                self.calendar_month_override,
                self.calendar_weekdays,
                self.short_weekdays,
                self.short_months,
                self.weather_labels,
                self.year,
                self.month,
            )
        )

    def tag(self) -> str:
        """Filesystem-safe slug identifying this locale or customization."""
        raw_code = re.sub(r"[^a-z0-9_-]+", "", (self.code or "en").lower()) or "custom"
        if raw_code == "custom":
            return "custom"
        if self.has_text_overrides():
            return f"{raw_code}_custom"
        return raw_code

    def cache_key(self) -> tuple:
        return (
            self.code,
            self.drum_header,
            self.drum_weekdays,
            self.calendar_months,
            self.calendar_month_override,
            self.calendar_weekdays,
            self.short_weekdays,
            self.short_months,
            self.weather_labels,
            self.year,
            self.month,
        )


@dataclass(frozen=True)
class ResolvedLocale:
    code: str
    base_code: str
    drum_header: str
    drum_weekdays: tuple[str, ...]        # 0=Sunday .. 6=Saturday
    calendar_months: tuple[str, ...]      # 12 names (Jan..Dec)
    calendar_weekdays: tuple[str, ...]    # 7 names (Mon..Sun)
    short_weekdays: tuple[str, ...]       # 7 names (0=Sunday .. 6=Saturday)
    short_months: tuple[str, ...]         # 12 names (Jan..Dec)
    weather_labels: tuple[str, ...]       # 7 names ([0,1,2,4,8,15,18])
    hud_units: tuple[str, str, str, str]  # (steps, battery, energy, kcal)
    year: int
    month: int                            # 1..12
    calendar_month_label: str
    cache_key: tuple


_LOCALE_OVERRIDE: ContextVar[Optional[LocaleCustomization]] = ContextVar(
    "klokfaces_locale_override", default=None
)


def get_active_locale_override() -> Optional[LocaleCustomization]:
    return _LOCALE_OVERRIDE.get()


@contextmanager
def use_locale_override(custom: Optional[LocaleCustomization]) -> Iterator[None]:
    token = _LOCALE_OVERRIDE.set(custom)
    try:
        yield
    finally:
        _LOCALE_OVERRIDE.reset(token)


_WEEKDAY_SPRITE_SLUGS: frozenset[str] = frozenset((
    "utility", "terracotta", "sunny_prism", "orb_bot",
    "cozy_plush", "retro_film", "memoji", "octopus",
))
_WEATHER_SPRITE_SLUGS: frozenset[str] = frozenset(("actanalog",))
_HUD_SLUGS: frozenset[str] = frozenset(("ultratr", "silk_ribbon"))


def face_text_kind(slug: str) -> Optional[str]:
    """Return localization category ('drum', 'calendar', 'weekday', 'weather', 'hud') or None."""
    if slug.startswith("drum_"):
        return "drum"
    if slug.startswith("calendar_"):
        return "calendar"
    if slug in _WEEKDAY_SPRITE_SLUGS:
        return "weekday"
    if slug in _WEATHER_SPRITE_SLUGS:
        return "weather"
    if slug in _HUD_SLUGS:
        return "hud"
    return None


def resolve_locale(lang: str = "en") -> ResolvedLocale:
    """Resolve effective locale strings and date context merging built-in presets + active override."""
    override = _LOCALE_OVERRIDE.get()
    raw_code = (override.code if override else lang) or "en"
    base_code = raw_code.lower()
    preset = BUILTIN_LOCALES.get(base_code, BUILTIN_LOCALES["tr" if base_code == "tr" else "en"])

    today = datetime.date.today()
    year = today.year
    month = today.month
    drum_header = preset.drum_header
    drum_weekdays = preset.drum_weekdays
    calendar_months = preset.calendar_months
    calendar_weekdays = preset.calendar_weekdays
    short_weekdays = preset.short_weekdays
    short_months = preset.short_months
    weather_labels = preset.weather_labels
    hud_units = preset.hud_units
    month_label_override: Optional[str] = None

    if override is not None:
        if override.year is not None:
            year = max(1, min(9999, int(override.year)))
        if override.month is not None:
            month = max(1, min(12, int(override.month)))
        if override.drum_header:
            drum_header = clip_drum_word(upper_preserve_tr(override.drum_header, preset.code))
        if override.drum_weekdays and len(override.drum_weekdays) == 7:
            drum_weekdays = tuple(clip_drum_word(upper_preserve_tr(w, preset.code)) for w in override.drum_weekdays)
        if override.calendar_months and len(override.calendar_months) == 12:
            calendar_months = tuple(m.strip() for m in override.calendar_months)
        if override.calendar_weekdays and len(override.calendar_weekdays) == 7:
            calendar_weekdays = tuple(w.strip() for w in override.calendar_weekdays)
        if override.short_weekdays and len(override.short_weekdays) == 7:
            short_weekdays = tuple(w.strip() for w in override.short_weekdays)
        if override.short_months and len(override.short_months) == 12:
            short_months = tuple(m.strip() for m in override.short_months)
        if override.weather_labels and len(override.weather_labels) == 7:
            weather_labels = tuple(w.strip() for w in override.weather_labels)
        if override.calendar_month_override:
            month_label_override = override.calendar_month_override.strip()

    month_label = month_label_override or calendar_months[month - 1]
    effective_code = override.tag() if override is not None else preset.code
    key = (
        effective_code,
        drum_header,
        drum_weekdays,
        calendar_months,
        month_label,
        calendar_weekdays,
        short_weekdays,
        short_months,
        weather_labels,
        hud_units,
        year,
        month,
    )
    return ResolvedLocale(
        code=effective_code,
        base_code=preset.code,
        drum_header=drum_header,
        drum_weekdays=drum_weekdays,
        calendar_months=calendar_months,
        calendar_weekdays=calendar_weekdays,
        short_weekdays=short_weekdays,
        short_months=short_months,
        weather_labels=weather_labels,
        hud_units=hud_units,
        year=year,
        month=month,
        calendar_month_label=month_label,
        cache_key=key,
    )
