"""
Canonical Catalog of all 95 Curated Klokfaces & Target Device Registry Loader.

Single source of truth mapping repository watchface folders (`faces/*`)
to rich human metadata (display title, category, strap color, EN/TR availability) and loading
all target smartwatch profiles from `devices/registry.json`.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from klokfaces.core.ir import KlokFaceIR
from klokfaces.ingest.miwtool_bin import decode_miwtool_bin

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
REGISTRY_PATH = REPO_ROOT / "devices" / "registry.json"
FACES_DIR = REPO_ROOT / "faces"
RW2L_FACES_DIR = FACES_DIR


@dataclass(frozen=True)
class FaceCatalogEntry:
    slug: str
    title: str
    preview_name: str
    category: str
    strap: str  # "black" | "cream"
    summary_tr: str
    summary_en: str


@dataclass(frozen=True)
class TargetDeviceProfile:
    id: str
    brand: str
    family: str
    model: str
    compatible_models: list[str]
    shape: str  # "rect" | "round" | "pill"
    width: int
    height: int
    corner_radius: int
    preview_size: tuple[int, int]
    display_type: str  # "amoled" | "lcd" | "mip"
    aod_supported: bool
    format: str
    exporter: str
    exporter_params: dict = field(default_factory=dict)
    delivery_tier: str = "direct-binary"
    package_ext: str = ".zip"
    store_account_required: bool = False
    dev_account_required: bool = False
    install_methods: list[str] = field(default_factory=list)
    install_guide_tr: str = ""
    install_guide_en: str = ""
    status: str = "active"
    path: Optional[str] = None

    @property
    def is_round(self) -> bool:
        return self.shape == "round"

    @property
    def is_pill(self) -> bool:
        return self.shape == "pill"


# All 95 curated faces in `faces/`
# (Includes 27 Bauhaus + 2 Hourly Bauhaus + 14 Monochrome Dark Calendar + 1 Daily Monochrome Calendar)
CURATED_FACES: tuple[FaceCatalogEntry, ...] = (
    # Bauhaus & Minimal
    FaceCatalogEntry(
        "minimal_60", "Minimal 60", "Minimal_60", "Bauhaus & Minimal", "black",
        "Saf siyah modernist analog kadran, dengeli 60 çevre çizgisi ve ikonik kadmiyum sarı saniye ibresi.",
        "Pure-black modernist analog dial with balanced 60-tick perimeter track and cadmium-yellow second needle.",
    ),
    FaceCatalogEntry(
        "bauhaus_white", "Bauhaus White", "Bauhaus_White", "Bauhaus & Minimal", "cream",
        "Saf beyaz porselen kadran, antrasit Bauhaus rakamlar, dış 05..60 dakika çemberi ve 3B krom ibreler.",
        "Pure white porcelain dial with charcoal Bauhaus numerals, outer 05..60 track, and 3D sculpted chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_mint", "Bauhaus Mint", "Bauhaus_Mint", "Bauhaus & Minimal", "cream",
        "Buz nane mat kadran, koyu petrol yeşili Bauhaus tipografisi, 3B krom batonlar ve krom ibreler.",
        "Matte ice-mint dial with deep petrol-teal Bauhaus numerals, 3D chrome batons, and sculpted silver hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_mist", "Bauhaus Mist", "Bauhaus_Mist", "Bauhaus & Minimal", "black",
        "Soğuk gümüş-sis mat kadran, koyu arduvaz laciverti rakamlar ve 3B krom ibreler.",
        "Cool silver-mist matte dial with deep slate-navy numerals and 3D polished chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_navy", "Bauhaus Navy", "Bauhaus_Navy", "Bauhaus & Minimal", "black",
        "Gece laciverti mat kadran, pastel nane-buz rakamlar, turkuaz çizgiler ve 3B krom ibreler.",
        "Midnight navy matte dial with pale mint-ice numerals, aqua ticks, and 3D chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_green", "Bauhaus Green", "Bauhaus_Green", "Bauhaus & Minimal", "black",
        "Zümrüt yeşili mat kadran, parlak limon yeşili Bauhaus rakamlar, nane çizgiler ve 3B krom ibreler.",
        "Emerald green matte dial with chartreuse-lime numerals, mint ticks, and warm lime-lume chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_cyan", "Bauhaus Cyan", "Bauhaus_Cyan", "Bauhaus & Minimal", "black",
        "Canlı gök mavisi (cyan) mat kadran, saf beyaz rakamlar, buz camgöbeği çizgiler ve 3B krom ibreler.",
        "Vibrant cerulean cyan matte dial with crisp white numerals, ice-cyan ticks, and chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_peach", "Bauhaus Peach", "Bauhaus_Peach", "Bauhaus & Minimal", "cream",
        "Sıcak şeftali/kayısı mat kadran, koyu espresso kahve rakamlar ve 3B krom ibreler.",
        "Warm apricot-peach matte dial with deep espresso numerals and sculpted chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_yellow", "Bauhaus Yellow", "Bauhaus_Yellow", "Bauhaus & Minimal", "black",
        "Canlı altın sarısı Bauhaus mat kadran, koyu maun-espresso rakamlar ve 3B krom ibreler.",
        "Vivid Bauhaus golden-yellow matte dial with dark mahogany numerals and 3D chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_cream", "Bauhaus Cream", "Bauhaus_Cream", "Bauhaus & Minimal", "cream",
        "Sıcak şampanya kum-krem mat kadran, ceviz kahvesi rakamlar ve 3B krom ibreler.",
        "Warm champagne-sand matte dial with walnut-brown numerals and 3D chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_sage", "Bauhaus Sage", "Bauhaus_Sage", "Bauhaus & Minimal", "cream",
        "Pastel adaçayı yeşili mat kadran, koyu zeytin-orman yeşili rakamlar ve 3B krom ibreler.",
        "Pastel sage-green matte dial with deep olive-forest numerals and 3D chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_lavender", "Bauhaus Lavender", "Bauhaus_Lavender", "Bauhaus & Minimal", "cream",
        "Pastel lavanta-periwinkle mat kadran, koyu çivit laciverti rakamlar ve 3B krom ibreler.",
        "Pastel periwinkle-lavender matte dial with deep indigo numerals and 3D chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_slate", "Bauhaus Slate", "Bauhaus_Slate", "Bauhaus & Minimal", "black",
        "Koyu grafit-arduvaz mat seramik kadran, saf beyaz Bauhaus rakamlar, gri çizgiler ve 3B krom ibreler.",
        "Dark graphite slate matte dial with crisp pure-white numerals, subtle grey ticks, and 3D chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_noir", "Bauhaus Noir", "Bauhaus_Noir", "Bauhaus & Minimal", "black",
        "Mat siyah (Noir) obsidyen kadran, parlak beyaz Bauhaus rakamlar, koyu gri çizgiler ve 3B krom ibreler.",
        "Matte obsidian Noir dial with crisp white Bauhaus numerals, understated dark-grey ticks, and 3D chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_hourly_light", "Bauhaus Hourly Light", "Bauhaus_Hourly_Light", "Bauhaus & Minimal", "cream",
        "Her saat başı 12 gündüz Bauhaus seramik rengi arasında otomatik geçiş yapan canlı kadran ve 3B krom ibreler.",
        "Autonomous hourly color-shifting Daytime Bauhaus dial cycling 12 ceramic colorways with 3D chrome hands.",
    ),
    # Bauhaus Night Lume (Exact 14 Super-LumiNova Dark-Mode Editions)
    FaceCatalogEntry(
        "bauhaus_lume_red", "Bauhaus Lume Red", "Bauhaus_Lume_Red", "Bauhaus Night Lume", "black",
        "Gece görüş kırmızısı (#DF0E0F) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with tactical night-vision red Super-LumiNova and stealth dark-chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_lume_orange", "Bauhaus Lume Orange", "Bauhaus_Lume_Orange", "Bauhaus Night Lume", "black",
        "Parlak turuncu (#FF950E) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with vivid amber-orange Super-LumiNova and stealth dark-chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_lume_lavender", "Bauhaus Lume Lavender", "Bauhaus_Lume_Lavender", "Bauhaus Night Lume", "black",
        "Lavanta moru (#B6AFFF) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with soft periwinkle-lavender Super-LumiNova and stealth dark-chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_lume_pink", "Bauhaus Lume Pink", "Bauhaus_Lume_Pink", "Bauhaus Night Lume", "black",
        "Pastel gül pembesi (#FFA5C4) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with pastel rose-pink Super-LumiNova and stealth dark-chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_lume_seafoam", "Bauhaus Lume Seafoam", "Bauhaus_Lume_Seafoam", "Bauhaus Night Lume", "black",
        "Deniz köpüğü nane (#95D8C3) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with seafoam-mint Super-LumiNova and stealth dark-chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_lume_sky", "Bauhaus Lume Sky", "Bauhaus_Lume_Sky", "Bauhaus Night Lume", "black",
        "Gök mavisi (#7CE5FF) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with bright sky-blue Super-LumiNova and stealth dark-chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_lume_cyan", "Bauhaus Lume Cyan", "Bauhaus_Lume_Cyan", "Bauhaus Night Lume", "black",
        "Elektrik camgöbeği (#0CF4FF) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with electric cyan Super-LumiNova and stealth dark-chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_lume_amber", "Bauhaus Lume Amber", "Bauhaus_Lume_Amber", "Bauhaus Night Lume", "black",
        "Sıcak radyum-amber (#FFD9A8) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with warm radium cream-amber Super-LumiNova and stealth dark-chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_lume_green", "Bauhaus Lume Green", "Bauhaus_Lume_Green", "Bauhaus Night Lume", "black",
        "Klasik neon C3 yeşil (#2AFF27) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with classic neon C3 green Super-LumiNova and stealth dark-chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_lume_aqua", "Bauhaus Lume Aqua", "Bauhaus_Lume_Aqua", "Bauhaus Night Lume", "black",
        "Canlı turkuaz (#0BFFD1) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with vivid turquoise-aqua Super-LumiNova and stealth dark-chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_lume_yellow", "Bauhaus Lume Yellow", "Bauhaus_Lume_Yellow", "Bauhaus Night Lume", "black",
        "Elektrik sarısı (#FFEC52) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with electric yellow Super-LumiNova and stealth dark-chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_lume_lime", "Bauhaus Lume Lime", "Bauhaus_Lume_Lime", "Bauhaus Night Lume", "black",
        "Pastel limon-nane (#A1FFB5) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with pastel mint-lime Super-LumiNova and stealth dark-chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_lume_ice", "Bauhaus Lume Ice", "Bauhaus_Lume_Ice", "Bauhaus Night Lume", "black",
        "Buzul camgöbeği (#7EFFFF) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with glacial ice-cyan Super-LumiNova and stealth dark-chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_lume_white", "Bauhaus Lume White", "Bauhaus_Lume_White", "Bauhaus Night Lume", "black",
        "Saf parlak beyaz (#FFFFFF) fosforlu saf siyah OLED kadran ve koyu mat krom ibreler.",
        "Pure-black Night Lume dial with crisp pure-white Super-LumiNova and stealth dark-chrome hands.",
    ),
    FaceCatalogEntry(
        "bauhaus_hourly_dark", "Bauhaus Hourly Dark", "Bauhaus_Hourly_Dark", "Bauhaus Night Lume", "black",
        "Her saat başı 12 Night Lume fosfor rengi arasında otomatik geçiş yapan saf siyah OLED Bauhaus kadran.",
        "Autonomous hourly color-shifting Night Lume Bauhaus dial cycling 12 Super-LumiNova colors on pure OLED black.",
    ),
    FaceCatalogEntry(
        "numerals_duo", "Numerals Duo", "Numerals_Duo", "Bauhaus & Minimal", "black",
        "Tam ekran çift tonlu lavanta/çivit yuvarlatılmış blok dijital saat (SS / DD).",
        "Full-screen two-tone periwinkle and indigo sculptural stacked digital numerals.",
    ),
    FaceCatalogEntry(
        "utility", "Utility", "Utility", "Bauhaus & Minimal", "black",
        "Kömür grisi taktik kadran, krem rakamlar, dijital saat penceresi ve canlı gün/tarih diski.",
        "Charcoal field dial with cream numerals, live digital sub-clock, and bottom weekday-date aperture.",
    ),
    # Studio Companions
    FaceCatalogEntry(
        "terracotta", "Terracotta Loop", "Terracotta_Loop", "Studio Companions", "black",
        "Organik terakota halka amblemi, canlı hava durumu, tarih ve mercan kırmızısı batarya kapsülleri.",
        "Minimalist organic terracotta loop emblem with live weather, date, and coral battery pills.",
    ),
    FaceCatalogEntry(
        "sunny_prism", "Sunny Prism", "Sunny_Prism", "Studio Companions", "black",
        "Üst sesli başlıkta canlı saat/tarih, merkezde sarı geometrik karakter, altta adım ve pil kapsülleri.",
        "Playful yellow geometric character with top voice-style clock, live steps, and battery capsules.",
    ),
    FaceCatalogEntry(
        "orb_bot", "Orb Bot", "Orb_Bot", "Studio Companions", "black",
        "3B beyaz küre karakter, altın yıldız rozeti ve buzlu cam düğmelerde canlı hava durumu, tarih ve pil.",
        "3D white companion orb with golden star badge and frosted-glass live weather, date, and battery pills.",
    ),
    FaceCatalogEntry(
        "cozy_plush", "Cozy Plush", "Cozy_Plush", "Studio Companions", "cream",
        "3B peluş karakter, sağ üst dijital saat ve altta canlı hava durumu, tarih, pil düğmeleri.",
        "3D cozy plush companion with top-right clock and three live circular bottom complications.",
    ),
    # Classic & Luxury
    FaceCatalogEntry(
        "actanalog", "Activity Analog", "Activity_Analog", "Classic & Luxury", "black",
        "Canlı 3 halkalı aktivite kadranı (kalori/adım), köşe batarya göstergeleri ve hava durumu.",
        "Three-ring live activity analog dial with corner battery readouts, weather, and capsule hands.",
    ),
    FaceCatalogEntry(
        "clipper", "Clipper Classic", "Clipper_Classic", "Classic & Luxury", "cream",
        "Sıcak beyaz porselen kadran, özel Clipper tipografisi, canlı ayın günü penceresi ve turuncu saniye ibresi.",
        "Warm-white porcelain Clipper dial with bespoke numerals, live date bracket, and orange second hand.",
    ),
    FaceCatalogEntry(
        "desk_analog", "Industrial Clock 1", "Industrial_Clock_1", "Classic & Luxury", "cream",
        "Mat taş gövdeli, 3B iç oyuk çanaklı, 12 nokta indeksli, koyu antrasit kapsül ibreli ve Signal Orange vurgulu minimalist analog masa saati.",
        "Warm matte putty-stone recessed analog desk clock with 12 charcoal circular indices, sculpted capsule hands, and Signal Orange snooze tab.",
    ),
    FaceCatalogEntry(
        "desk_lcd", "Industrial Digital 1", "Industrial_Digital_1", "Digital & Calendar", "cream",
        "Mat taş gövde içinde lekesiz 3 satırlı 7-segment LCD, canlı saat/tarih/adım gösterimi ve Signal Orange yan tuş vurgulu dijital saat.",
        "Warm matte putty-stone recessed 3-row 7-segment LCD clock with live time, date, steps, and Signal Orange switch tab.",
    ),
    FaceCatalogEntry(
        "riviera_maritime", "Riviera Maritime", "Riviera_Maritime", "Classic & Luxury", "cream",
        "4 katmanlı deniz derinlik bantları, şamandıra grafiği, derinlik ölçeği ve geniş geometrik rakamlar.",
        "Four-layer nautical depth bands, floating buoy artwork, depth scales, and wide geometric numerals.",
    ),
    FaceCatalogEntry(
        "azure_sweep", "Azure Sweep", "Azure_Sweep", "Classic & Luxury", "black",
        "60 saniyelik elektrik mavisi tam çevre dolum halkası ve büyük dikey istifli geometrik dijital rakamlar.",
        "60-second clockwise electric-azure full-perimeter sweep ring with stacked white geometric digits.",
    ),
    FaceCatalogEntry(
        "retro_film", "Retro Film 200", "Retro_Film_200", "Classic & Luxury", "cream",
        "Retro 35mm altın sarısı gövde, 5 renkli film şeridi ve gömülü klasik 7-segment kronograf LCD ekranı.",
        "Retro 35mm golden-yellow shell with 5-color film stripes and recessed classic 7-segment chronograph LCD.",
    ),
    FaceCatalogEntry(
        "silk_ribbon", "Silk Ribbon", "Silk_Ribbon", "Classic & Luxury", "black",
        "Mor-kobalt-zümrüt ipek kurdele duvar kağıdı üzerinde tam ekran şeffaf saat, hava durumu, adım ve pil.",
        "Violet-to-emerald silk-ribbon backdrop with seamless edge-to-edge live clock, weather, steps, battery, and kcal.",
    ),
    # Calendar-Drum Collection — Dark OLED (16 Editions: Crimson, Gold, 13 Night Lume bands + Hourly Dark)
    FaceCatalogEntry(
        "drum_crimson", "Drum Crimson", "Drum_Crimson", "Drum Dark", "black",
        "Saf siyah OLED zemin, ikonik kızıl kırmızı orta bant, canlı DD.MM, HH:MM, 4 harfli gün (PAZT..PAZR) ve üst/alt SAAT/yıl tamburu.",
        "Pure-black OLED 5-row calendar drum with iconic crimson center band, live DD.MM, HH:MM, 4-letter weekday, and faded header/year.",
    ),
    FaceCatalogEntry(
        "drum_gold", "Drum Gold", "Drum_Gold", "Drum Dark", "black",
        "Saf siyah OLED zemin, sıcak altın orta bant, canlı DD.MM, HH:MM, 4 harfli gün ve üst/alt SAAT/yıl tamburu.",
        "Pure-black OLED 5-row calendar drum with warm gold center band, live DD.MM, HH:MM, 4-letter weekday, and faded header/year.",
    ),
    FaceCatalogEntry(
        "drum_orange", "Drum Orange", "Drum_Orange", "Drum Dark", "black",
        "Saf siyah OLED zemin, parlak turuncu (#FF950E) orta bant ve yüksek kontrast siyah saat rakamlı 5 satırlı tambur.",
        "Pure-black OLED 5-row calendar drum with vivid orange (#FF950E) center band and high-contrast black time numerals.",
    ),
    FaceCatalogEntry(
        "drum_lavender", "Drum Lavender", "Drum_Lavender", "Drum Dark", "black",
        "Saf siyah OLED zemin, lavanta moru (#B6AFFF) orta bant ve yüksek kontrast siyah saat rakamlı 5 satırlı tambur.",
        "Pure-black OLED 5-row calendar drum with periwinkle-lavender (#B6AFFF) center band and crisp black time numerals.",
    ),
    FaceCatalogEntry(
        "drum_pink", "Drum Pink", "Drum_Pink", "Drum Dark", "black",
        "Saf siyah OLED zemin, pastel gül pembesi (#FFA5C4) orta bantlı 5 satırlı tambur kadran.",
        "Pure-black OLED 5-row calendar drum with pastel rose-pink (#FFA5C4) center band and crisp black time numerals.",
    ),
    FaceCatalogEntry(
        "drum_seafoam", "Drum Seafoam", "Drum_Seafoam", "Drum Dark", "black",
        "Saf siyah OLED zemin, deniz köpüğü nane (#95D8C3) orta bantlı 5 satırlı tambur kadran.",
        "Pure-black OLED 5-row calendar drum with seafoam-mint (#95D8C3) center band and crisp black time numerals.",
    ),
    FaceCatalogEntry(
        "drum_sky", "Drum Sky", "Drum_Sky", "Drum Dark", "black",
        "Saf siyah OLED zemin, gök mavisi (#7CE5FF) orta bantlı 5 satırlı tambur kadran.",
        "Pure-black OLED 5-row calendar drum with bright sky-blue (#7CE5FF) center band and crisp black time numerals.",
    ),
    FaceCatalogEntry(
        "drum_cyan", "Drum Cyan", "Drum_Cyan", "Drum Dark", "black",
        "Saf siyah OLED zemin, elektrik camgöbeği (#0CF4FF) orta bantlı 5 satırlı tambur kadran.",
        "Pure-black OLED 5-row calendar drum with electric cyan (#0CF4FF) center band and crisp black time numerals.",
    ),
    FaceCatalogEntry(
        "drum_amber", "Drum Amber", "Drum_Amber", "Drum Dark", "black",
        "Saf siyah OLED zemin, sıcak radyum-amber (#FFD9A8) orta bantlı 5 satırlı tambur kadran.",
        "Pure-black OLED 5-row calendar drum with warm radium-amber (#FFD9A8) center band and crisp black time numerals.",
    ),
    FaceCatalogEntry(
        "drum_green", "Drum Green", "Drum_Green", "Drum Dark", "black",
        "Saf siyah OLED zemin, klasik neon C3 yeşil (#2AFF27) orta bantlı 5 satırlı tambur kadran.",
        "Pure-black OLED 5-row calendar drum with neon C3 green (#2AFF27) center band and crisp black time numerals.",
    ),
    FaceCatalogEntry(
        "drum_aqua", "Drum Aqua", "Drum_Aqua", "Drum Dark", "black",
        "Saf siyah OLED zemin, canlı turkuaz (#0BFFD1) orta bantlı 5 satırlı tambur kadran.",
        "Pure-black OLED 5-row calendar drum with vivid turquoise-aqua (#0BFFD1) center band and crisp black time numerals.",
    ),
    FaceCatalogEntry(
        "drum_yellow", "Drum Yellow", "Drum_Yellow", "Drum Dark", "black",
        "Saf siyah OLED zemin, elektrik sarısı (#FFEC52) orta bantlı 5 satırlı tambur kadran.",
        "Pure-black OLED 5-row calendar drum with electric yellow (#FFEC52) center band and crisp black time numerals.",
    ),
    FaceCatalogEntry(
        "drum_lime", "Drum Lime", "Drum_Lime", "Drum Dark", "black",
        "Saf siyah OLED zemin, pastel limon-nane (#A1FFB5) orta bantlı 5 satırlı tambur kadran.",
        "Pure-black OLED 5-row calendar drum with pastel mint-lime (#A1FFB5) center band and crisp black time numerals.",
    ),
    FaceCatalogEntry(
        "drum_ice", "Drum Ice", "Drum_Ice", "Drum Dark", "black",
        "Saf siyah OLED zemin, buzul camgöbeği (#7EFFFF) orta bantlı 5 satırlı tambur kadran.",
        "Pure-black OLED 5-row calendar drum with glacial ice-cyan (#7EFFFF) center band and crisp black time numerals.",
    ),
    FaceCatalogEntry(
        "drum_white", "Drum White", "Drum_White", "Drum Dark", "black",
        "Saf siyah OLED zemin, saf parlak beyaz (#FFFFFF) orta bantlı 5 satırlı tambur kadran.",
        "Pure-black OLED 5-row calendar drum with crisp pure-white (#FFFFFF) center band and black time numerals.",
    ),
    FaceCatalogEntry(
        "drum_hourly_dark", "Drum Hourly Dark", "Drum_Hourly_Dark", "Drum Dark", "black",
        "Her saat başı 12 parlak gece bandı rengi arasında otomatik geçiş yapan saf siyah OLED tambur kadran.",
        "Autonomous hourly color-shifting dark OLED 5-row calendar drum cycling 12 luminous bands.",
    ),
    # Calendar-Drum Collection — Daytime Colored (14 Editions: 13 Studio Palettes + Hourly Light)
    FaceCatalogEntry(
        "drum_day_mint", "Drum Day Mint", "Drum_Day_Mint", "Drum Daytime", "cream",
        "Buz nane yeşili zemin (#BEF1F2), derin petrol mavisi orta bant ve beyaz saat rakamlı gündüz tambur kadran.",
        "Ice-mint (#BEF1F2) daytime 5-row calendar drum with deep petrol-teal band and crisp white time numerals.",
    ),
    FaceCatalogEntry(
        "drum_day_white", "Drum Day White", "Drum_Day_White", "Drum Daytime", "cream",
        "Saf beyaz zemin (#FFFFFF), grafit rakamlar ve ikonik kızıl kırmızı orta bantlı gündüz tambur kadran.",
        "Pure-white (#FFFFFF) daytime 5-row calendar drum with graphite ink and iconic crimson center band.",
    ),
    FaceCatalogEntry(
        "drum_day_mist", "Drum Day Mist", "Drum_Day_Mist", "Drum Daytime", "black",
        "Sisli çelik grisi zemin (#B6C5CD) ve ikonik kızıl kırmızı orta bantlı gündüz tambur kadran.",
        "Cool steel-mist (#B6C5CD) daytime 5-row calendar drum with iconic crimson center band.",
    ),
    FaceCatalogEntry(
        "drum_day_navy", "Drum Day Navy", "Drum_Day_Navy", "Drum Daytime", "black",
        "Derin lacivert zemin (#1A2D52), açık nane rakamlar ve kızıl kırmızı orta bantlı gündüz tambur kadran.",
        "Deep navy (#1A2D52) daytime 5-row calendar drum with pale-mint ink and iconic crimson center band.",
    ),
    FaceCatalogEntry(
        "drum_day_green", "Drum Day Green", "Drum_Day_Green", "Drum Daytime", "black",
        "Zümrüt yeşil zemin (#0E8251), limon rakamlar ve koyu orman yeşili orta bantlı gündüz tambur kadran.",
        "Emerald-green (#0E8251) daytime 5-row calendar drum with chartreuse ink and deep forest center band.",
    ),
    FaceCatalogEntry(
        "drum_day_cyan", "Drum Day Cyan", "Drum_Day_Cyan", "Drum Daytime", "black",
        "Canlı turkuaz zemin (#0EADE6), beyaz rakamlar ve derin okyanus mavisi orta bantlı gündüz tambur kadran.",
        "Vivid sky-cyan (#0EADE6) daytime 5-row calendar drum with crisp white ink and deep ocean-blue band.",
    ),
    FaceCatalogEntry(
        "drum_day_peach", "Drum Day Peach", "Drum_Day_Peach", "Drum Daytime", "cream",
        "Sıcak şeftali zemin (#F1BE9D), espresso rakamlar ve yanık kiremit orta bantlı gündüz tambur kadran.",
        "Warm peach (#F1BE9D) daytime 5-row calendar drum with espresso ink and burnt-sienna center band.",
    ),
    FaceCatalogEntry(
        "drum_day_yellow", "Drum Day Yellow", "Drum_Day_Yellow", "Drum Daytime", "black",
        "Güneş sarısı zemin (#FFCD0E), bordo rakamlar ve koyu kestane orta bantlı gündüz tambur kadran.",
        "Solar yellow (#FFCD0E) daytime 5-row calendar drum with deep maroon ink and burgundy center band.",
    ),
    FaceCatalogEntry(
        "drum_day_cream", "Drum Day Cream", "Drum_Day_Cream", "Drum Daytime", "cream",
        "Sıcak krem kum zemin (#EDDAAA), kakao rakamlar ve kızıl kırmızı orta bantlı gündüz tambur kadran.",
        "Warm sand-cream (#EDDAAA) daytime 5-row calendar drum with cocoa ink and iconic crimson center band.",
    ),
    FaceCatalogEntry(
        "drum_day_sage", "Drum Day Sage", "Drum_Day_Sage", "Drum Daytime", "cream",
        "Adaçayı yeşili zemin (#C4D2B1), koyu yosun rakamlar ve yosun yeşili orta bantlı gündüz tambur kadran.",
        "Muted sage (#C4D2B1) daytime 5-row calendar drum with deep moss ink and forest-olive center band.",
    ),
    FaceCatalogEntry(
        "drum_day_lavender", "Drum Day Lavender", "Drum_Day_Lavender", "Drum Daytime", "cream",
        "Pastel lavanta zemin (#D0D5F2), çivit rakamlar ve derin çivit orta bantlı gündüz tambur kadran.",
        "Soft lavender (#D0D5F2) daytime 5-row calendar drum with deep indigo ink and cobalt-indigo center band.",
    ),
    FaceCatalogEntry(
        "drum_day_slate", "Drum Day Slate", "Drum_Day_Slate", "Drum Daytime", "black",
        "Orta kurşun grisi zemin (#535458), beyaz rakamlar ve kızıl kırmızı orta bantlı gündüz tambur kadran.",
        "Mid gunmetal-slate (#535458) daytime 5-row calendar drum with crisp white ink and crimson center band.",
    ),
    FaceCatalogEntry(
        "drum_day_noir", "Drum Day Noir", "Drum_Day_Noir", "Drum Daytime", "black",
        "Mat antrasit siyah zemin (#242527), beyaz rakamlar ve kızıl kırmızı orta bantlı gündüz tambur kadran.",
        "Matte obsidian-charcoal (#242527) daytime 5-row calendar drum with crisp white ink and crimson center band.",
    ),
    FaceCatalogEntry(
        "drum_hourly_light", "Drum Hourly Light", "Drum_Hourly_Light", "Drum Daytime", "cream",
        "Her saat başı 12 gündüz zemin ve kontrast bant paleti arasında otomatik geçiş yapan tambur kadran.",
        "Autonomous hourly color-shifting daytime 5-row calendar drum cycling 12 studio shell and band palettes.",
    ),
    # Monochrome Dark Calendar (Exact 14 Single-Color Editions matching Bauhaus Night Lume)
    FaceCatalogEntry(
        "calendar_red", "Calendar Red", "Calendar_Red", "Monochrome Calendar", "black",
        "Saf siyah OLED zemin üzerinde yalnızca gece görüş kırmızısı (#DF0E0F) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in night-vision red (#DF0E0F) shades.",
    ),
    FaceCatalogEntry(
        "calendar_orange", "Calendar Orange", "Calendar_Orange", "Monochrome Calendar", "black",
        "Saf siyah OLED zemin üzerinde yalnızca parlak turuncu (#FF950E) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in amber-orange (#FF950E) shades.",
    ),
    FaceCatalogEntry(
        "calendar_lavender", "Calendar Lavender", "Calendar_Lavender", "Monochrome Calendar", "black",
        "Saf siyah OLED zemin üzerinde yalnızca lavanta moru (#B6AFFF) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in periwinkle-lavender (#B6AFFF) shades.",
    ),
    FaceCatalogEntry(
        "calendar_pink", "Calendar Pink", "Calendar_Pink", "Monochrome Calendar", "black",
        "Saf siyah OLED zemin üzerinde yalnızca pastel gül pembesi (#FFA5C4) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in pastel rose-pink (#FFA5C4) shades.",
    ),
    FaceCatalogEntry(
        "calendar_seafoam", "Calendar Seafoam", "Calendar_Seafoam", "Monochrome Calendar", "black",
        "Saf siyah OLED zemin üzerinde yalnızca deniz köpüğü nane (#95D8C3) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in seafoam-mint (#95D8C3) shades.",
    ),
    FaceCatalogEntry(
        "calendar_sky", "Calendar Sky", "Calendar_Sky", "Monochrome Calendar", "black",
        "Saf siyah OLED zemin üzerinde yalnızca gök mavisi (#7CE5FF) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in bright sky-blue (#7CE5FF) shades.",
    ),
    FaceCatalogEntry(
        "calendar_cyan", "Calendar Cyan", "Calendar_Cyan", "Monochrome Calendar", "black",
        "Saf siyah OLED zemin üzerinde yalnızca elektrik camgöbeği (#0CF4FF) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in electric cyan (#0CF4FF) shades.",
    ),
    FaceCatalogEntry(
        "calendar_amber", "Calendar Amber", "Calendar_Amber", "Monochrome Calendar", "black",
        "Saf siyah OLED zemin üzerinde yalnızca sıcak radyum-amber (#FFD9A8) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in radium cream-amber (#FFD9A8) shades.",
    ),
    FaceCatalogEntry(
        "calendar_green", "Calendar Green", "Calendar_Green", "Monochrome Calendar", "black",
        "Saf siyah OLED zemin üzerinde yalnızca klasik neon C3 yeşil (#2AFF27) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in neon C3 green (#2AFF27) shades.",
    ),
    FaceCatalogEntry(
        "calendar_aqua", "Calendar Aqua", "Calendar_Aqua", "Monochrome Calendar", "black",
        "Saf siyah OLED zemin üzerinde yalnızca canlı turkuaz (#0BFFD1) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in turquoise-aqua (#0BFFD1) shades.",
    ),
    FaceCatalogEntry(
        "calendar_yellow", "Calendar Yellow", "Calendar_Yellow", "Monochrome Calendar", "black",
        "Saf siyah OLED zemin üzerinde yalnızca elektrik sarısı (#FFEC52) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in electric yellow (#FFEC52) shades.",
    ),
    FaceCatalogEntry(
        "calendar_lime", "Calendar Lime", "Calendar_Lime", "Monochrome Calendar", "black",
        "Saf siyah OLED zemin üzerinde yalnızca pastel limon-nane (#A1FFB5) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in pastel mint-lime (#A1FFB5) shades.",
    ),
    FaceCatalogEntry(
        "calendar_ice", "Calendar Ice", "Calendar_Ice", "Monochrome Calendar", "black",
        "Saf siyah OLED zemin üzerinde yalnızca buzul camgöbeği (#7EFFFF) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in glacial ice-cyan (#7EFFFF) shades.",
    ),
    FaceCatalogEntry(
        "calendar_white", "Calendar White", "Calendar_White", "Monochrome Calendar", "black",
        "Saf siyah OLED zemin üzerinde yalnızca saf beyaz (#FFFFFF) tonlarında monokrom aylık takvim.",
        "Pure-black OLED monochrome monthly calendar strictly in pure white (#FFFFFF) shades.",
    ),
    FaceCatalogEntry(
        "calendar_daily", "Calendar Daily", "Calendar_Daily", "Monochrome Calendar", "black",
        "Her gün 14 Bauhaus Night Lume rengi arasında otomatik geçiş yapan saf siyah monokrom aylık takvim.",
        "Autonomous daily color-shifting monochrome OLED calendar cycling all 14 Night Lume colors.",
    ),
    FaceCatalogEntry(
        "ultratr", "Ultra Digital", "Ultra_Digital", "Digital & Calendar", "black",
        "Dakikayla dolan tam çevre çizgileri, üst tarih satırı, dev dijital saat ve canlı hava durumu.",
        "Progressive minute-fill full-perimeter ticks, top date bar, bold compressed HH:MM, and live weather.",
    ),
    # Character & Diver
    FaceCatalogEntry(
        "diver_light", "Royal Diver Light", "Royal_Diver_Light", "Character & Diver", "cream",
        "Kraliyet mavisi seramik dalgıç bezeli, porselen beyaz kadran, minimalist pusula amblemi ve 3 yönünde tarih penceresi.",
        "Royal-blue ceramic diver bezel, porcelain-white dial, minimalist compass star emblem, and 3-o'clock date window.",
    ),
    FaceCatalogEntry(
        "diver_indigo", "Royal Diver Indigo", "Royal_Diver_Indigo", "Character & Diver", "black",
        "İki tonlu beyaz/çivit dalgıç bezeli, mor güneş ışını kadran, minimalist pusula amblemi ve fosforlu ibreler.",
        "Two-tone white/indigo diver bezel, sunburst indigo dial, minimalist compass star emblem, and luminous diver hands.",
    ),
    FaceCatalogEntry(
        "memoji", "Unicorn 3D", "Unicorn_3D", "Character & Diver", "black",
        "Mor spot ışığı önünde 3B tek boynuzlu at figürü, üstte şeffaf canlı gün/tarih ve büyük dijital saat.",
        "3D stylized unicorn over a deep-violet spotlight with floating live weekday-date and bold HH:MM.",
    ),
    FaceCatalogEntry(
        "polka_arms", "Polka Character", "Polka_Character", "Character & Diver", "cream",
        "Klasik puantiyeli karakter kadranı ve gerçek zamanlı dönen eldivenli kollarla saat/dakika gösterimi.",
        "Classic polka-dot character watchface with hardware-rotating gloved arms indicating hour and minute.",
    ),
    FaceCatalogEntry(
        "octopus", "Octopus", "Octopus", "Character & Diver", "black",
        "3B parlak mercan pembe ahtapot, üstte canlı tarih/saat ve altta adım + kalori aktivite çubuğu.",
        "3D glossy coral-pink octopus with floating top date/clock and live bottom steps & calories bar.",
    ),
)

FACE_BY_SLUG: dict[str, FaceCatalogEntry] = {entry.slug: entry for entry in CURATED_FACES}


def load_device_registry(registry_path: Path = REGISTRY_PATH) -> list[TargetDeviceProfile]:
    """Load all target smartwatch profiles from `devices/registry.json`."""
    raw = json.loads(registry_path.read_text(encoding="utf-8"))
    out: list[TargetDeviceProfile] = []
    for item in raw.get("devices", []):
        ps = item.get("preview_size", [item["width"], item["height"]])
        out.append(
            TargetDeviceProfile(
                id=item["id"],
                brand=item["brand"],
                family=item.get("family", item["brand"]),
                model=item["model"],
                compatible_models=list(item.get("compatible_models", [item["model"]])),
                shape=item["shape"],
                width=int(item["width"]),
                height=int(item["height"]),
                corner_radius=int(item.get("corner_radius", min(item["width"], item["height"]) // 2 if item["shape"] == "round" else 48)),
                preview_size=(int(ps[0]), int(ps[1])),
                display_type=item.get("display_type", "amoled"),
                aod_supported=bool(item.get("aod_supported", True)),
                format=item["format"],
                exporter=item.get("exporter", item["format"]),
                exporter_params=dict(item.get("exporter_params", {})),
                delivery_tier=item.get("delivery_tier", "direct-binary"),
                package_ext=item.get("package_ext", ".zip"),
                store_account_required=bool(item.get("store_account_required", False)),
                dev_account_required=bool(item.get("dev_account_required", False)),
                install_methods=list(item.get("install_methods", [])),
                install_guide_tr=item.get("install_guide_tr", ""),
                install_guide_en=item.get("install_guide_en", ""),
                status=item.get("status", "active"),
                path=item.get("path"),
            )
        )
    return out


def available_languages_for_face(slug: str, faces_dir: Path = RW2L_FACES_DIR) -> list[str]:
    """Return available binary variants (`['en']` or `['en', 'tr']`), supporting procedural-only faces."""
    fdir = faces_dir / slug
    langs: list[str] = []
    if (fdir / f"{slug}.bin").is_file():
        langs.append("en")
    if (fdir / f"{slug}_tr.bin").is_file():
        langs.append("tr")
    if not langs:
        import klokfaces.adapters  # noqa: F401
        from klokfaces.core.layout import PROCEDURAL_ADAPTERS

        if slug in PROCEDURAL_ADAPTERS:
            langs.append("en")
    return langs


def load_face_ir(slug: str, lang: str = "en", faces_dir: Path = RW2L_FACES_DIR) -> KlokFaceIR:
    """
    Load a curated watchface into `KlokFaceIR`, falling back cleanly if `lang` is universal.
    For brand-new procedural watchfaces that have no prebuilt `.bin` yet, builds directly
    from `PROCEDURAL_ADAPTERS[slug]` so they work across all 12 ecosystems on Day 1.
    """
    if slug not in FACE_BY_SLUG:
        raise KeyError(f"Unknown watchface slug: {slug!r}. Available: {sorted(FACE_BY_SLUG)}")
    entry = FACE_BY_SLUG[slug]
    fdir = faces_dir / slug
    tr_bin = fdir / f"{slug}_tr.bin"
    en_bin = fdir / f"{slug}.bin"
    chosen_bin = tr_bin if (lang == "tr" and tr_bin.is_file()) else en_bin
    actual_lang = "tr" if chosen_bin == tr_bin else "en"

    if not chosen_bin.is_file():
        import klokfaces.adapters  # noqa: F401
        from klokfaces.core.layout import PROCEDURAL_ADAPTERS

        if slug in PROCEDURAL_ADAPTERS:
            rw2l_dev = next(
                (d for d in load_device_registry() if d.id == "xiaomi-redmi-watch-2-lite"),
                TargetDeviceProfile(
                    id="xiaomi-redmi-watch-2-lite",
                    brand="Xiaomi / Redmi / POCO",
                    family="Xiaomi Vela v1",
                    model="Redmi Watch 2 Lite",
                    compatible_models=["Redmi Watch 2 Lite"],
                    shape="rect",
                    width=320,
                    height=360,
                    corner_radius=54,
                    preview_size=(178, 200),
                    display_type="lcd",
                    aod_supported=False,
                    format="miwtool-bin",
                    exporter="miwtool-bin",
                    exporter_params={},
                    delivery_tier="direct-binary",
                    package_ext=".bin",
                    store_account_required=False,
                    dev_account_required=False,
                ),
            )
            ir = PROCEDURAL_ADAPTERS[slug](rw2l_dev, lang=actual_lang, aod=False)
            ir.source_path = None
            return ir
        raise FileNotFoundError(f"Watchface binary not found: {chosen_bin}")

    return decode_miwtool_bin(
        chosen_bin,
        slug=entry.slug,
        title=entry.title,
        lang=actual_lang,
        category=entry.category,
        strap=entry.strap,
        mockup_path=fdir / "mockup.png",
    )
