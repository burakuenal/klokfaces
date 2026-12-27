"""
Zero-Backend Static Web Catalog & Store-Free Sideload Hub Generator (`site/`).

Builds a self-contained static storefront (`site/index.html`, `site/catalog.json`,
`site/previews/...`) deployable directly to GitHub Pages / Cloudflare Pages / Netlify
with zero server and zero app-store gatekeepers:
  - Searchable picker for 166+ smartwatch & smartband models across 12 ecosystems
  - Bilingual Turkish / English UI toggle
  - Framed (strap) vs Frameless toggle + Category filter across all curated faces
  - Interactive Live Bezel Simulator (renders face inside selected watch's exact
    Round, Rectangular, or Pill bezel with Active vs OLED AOD preview & real-time clock)
  - Direct package download links (when built into `site/packages/` or `dist/packages/`)
    + step-by-step Store-Free Sideload Guide & CLI command for the chosen watch
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from klokfaces.core.catalog import (
    CURATED_FACES,
    REPO_ROOT,
    available_languages_for_face,
    load_device_registry,
)


def build_static_site(
    out_dir: Path,
    dist_packages_dir: Path | None = None,
    copy_packages: bool = False,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    previews_src = REPO_ROOT / "previews"
    previews_dst = out_dir / "previews"
    if previews_src.is_dir():
        if previews_dst.exists():
            shutil.rmtree(previews_dst)
        shutil.copytree(previews_src, previews_dst)

    devices = load_device_registry()
    faces_payload = []
    for entry in CURATED_FACES:
        langs = available_languages_for_face(entry.slug)
        faces_payload.append(
            {
                "slug": entry.slug,
                "title": entry.title,
                "preview_name": entry.preview_name,
                "category": entry.category,
                "strap": entry.strap,
                "langs": langs,
                "summary_tr": entry.summary_tr,
                "summary_en": entry.summary_en,
                "round_url": f"previews/round/{entry.preview_name}.png",
                "rect_url": f"previews/rect/{entry.preview_name}.png",
                "pill_url": f"previews/pill/{entry.preview_name}.png",
            }
        )

    # Index any pre-built packages in `dist_packages_dir`
    available_pkgs: dict[str, str] = {}
    if dist_packages_dir and dist_packages_dir.is_dir():
        if copy_packages:
            pkg_dst_root = out_dir / "packages"
            if pkg_dst_root.exists():
                shutil.rmtree(pkg_dst_root)
            pkg_dst_root.mkdir(parents=True, exist_ok=True)

        for dev in devices:
            t_dir = dist_packages_dir / dev.id
            if not t_dir.is_dir():
                continue
            for sub in sorted(t_dir.iterdir()):
                if not sub.is_dir():
                    continue
                # Locate main package file matching `dev.package_ext`
                matches = sorted(sub.glob(f"*{dev.package_ext}"))
                if not matches:
                    continue
                pkg_file = matches[0]
                key = f"{dev.id}:{sub.name}"
                if copy_packages:
                    rel = Path("packages") / dev.id / pkg_file.name
                    dst_f = out_dir / rel
                    dst_f.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(pkg_file, dst_f)
                    available_pkgs[key] = rel.as_posix()
                else:
                    try:
                        rel_ext = pkg_file.relative_to(out_dir)
                        available_pkgs[key] = rel_ext.as_posix()
                    except ValueError:
                        available_pkgs[key] = f"../dist/packages/{dev.id}/{sub.name}/{pkg_file.name}"

    devices_payload = [
        {
            "id": d.id,
            "brand": d.brand,
            "family": d.family,
            "model": d.model,
            "compatible_models": d.compatible_models,
            "shape": d.shape,
            "width": d.width,
            "height": d.height,
            "corner_radius": d.corner_radius,
            "display_type": d.display_type,
            "aod_supported": d.aod_supported,
            "exporter": d.exporter,
            "delivery_tier": d.delivery_tier,
            "package_ext": d.package_ext,
            "install_methods": d.install_methods,
            "install_guide_tr": d.install_guide_tr,
            "install_guide_en": d.install_guide_en,
        }
        for d in devices
    ]

    total_variants = sum(len(f["langs"]) for f in faces_payload)
    total_ecosystems = len({d["exporter"] for d in devices_payload})
    catalog_data = {
        "name": "Klokfaces",
        "total_faces": len(faces_payload),
        "total_variants": total_variants,
        "total_ecosystems": total_ecosystems,
        "total_targets": len(devices_payload),
        "total_compatible_models": sum(len(d["compatible_models"]) for d in devices_payload),
        "faces": faces_payload,
        "devices": devices_payload,
        "packages": available_pkgs,
    }
    (out_dir / "catalog.json").write_text(json.dumps(catalog_data, indent=2, ensure_ascii=False), encoding="utf-8")

    html = _build_index_html(catalog_data)
    index_path = out_dir / "index.html"
    index_path.write_text(html, encoding="utf-8")
    return index_path


def _build_index_html(catalog_data: dict) -> str:
    embedded_json = json.dumps(catalog_data, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="tr">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Klokfaces — Mağazasız Akıllı Saat Kadran Stüdyosu</title>
  <style>
    :root {{
      --bg: #0b0d12;
      --surface: #141821;
      --surface-2: #1c2230;
      --border: #283044;
      --text: #f3f5f9;
      --muted: #95a0b8;
      --accent: #f7c616;
      --accent-2: #38bdf8;
      --ok: #34d399;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", system-ui, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
      padding-bottom: 64px;
    }}
    .container {{ max-width: 1320px; margin: 0 auto; padding: 0 24px; }}
    header {{
      border-bottom: 1px solid var(--border);
      background: rgba(11, 13, 18, 0.88);
      backdrop-filter: blur(14px);
      position: sticky;
      top: 0;
      z-index: 40;
    }}
    .topbar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      padding: 16px 0;
      gap: 16px;
      flex-wrap: wrap;
    }}
    .brand {{ display: flex; align-items: center; gap: 12px; }}
    .brand-dot {{
      width: 14px; height: 14px; border-radius: 50%;
      background: var(--accent);
      box-shadow: 0 0 16px rgba(247, 198, 22, 0.55);
    }}
    .brand h1 {{ font-size: 1.28rem; font-weight: 700; letter-spacing: -0.02em; }}
    .badge-pill {{
      font-size: 0.75rem; font-weight: 600;
      padding: 4px 10px; border-radius: 999px;
      background: rgba(52, 211, 153, 0.14);
      color: var(--ok);
      border: 1px solid rgba(52, 211, 153, 0.3);
    }}
    .controls-row {{ display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }}
    button, select, input {{
      font: inherit;
      color: var(--text);
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 8px 13px;
      transition: 0.15s ease;
    }}
    button {{ cursor: pointer; font-weight: 500; }}
    button:hover, select:hover {{ border-color: #435070; }}
    button.active {{
      background: var(--accent);
      color: #0b0d12;
      border-color: var(--accent);
      font-weight: 700;
    }}
    .hero {{ padding: 36px 0 24px; }}
    .hero h2 {{ font-size: 2rem; letter-spacing: -0.03em; margin-bottom: 10px; }}
    .hero p {{ color: var(--muted); max-width: 780px; font-size: 1.02rem; }}
    .stats {{
      display: flex; gap: 14px; flex-wrap: wrap; margin-top: 20px;
    }}
    .stat-card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 12px 18px;
      min-width: 165px;
    }}
    .stat-card .num {{ font-size: 1.45rem; font-weight: 800; color: var(--accent); }}
    .stat-card .lbl {{ font-size: 0.8rem; color: var(--muted); }}

    .device-panel {{
      background: linear-gradient(145deg, #151a25, #11151e);
      border: 1px solid var(--border);
      border-radius: 18px;
      padding: 20px 22px;
      margin: 12px 0 26px;
      display: grid;
      grid-template-columns: 1.1fr 1.4fr;
      gap: 20px;
      align-items: center;
    }}
    @media (max-width: 860px) {{ .device-panel {{ grid-template-columns: 1fr; }} }}
    .device-picker-col label {{
      display: block; font-size: 0.82rem; font-weight: 600; color: var(--accent-2);
      text-transform: uppercase; letter-spacing: 0.05em; margin-bottom: 8px;
    }}
    .device-search-wrap {{ display: flex; gap: 10px; flex-wrap: wrap; }}
    .device-search-wrap input {{ flex: 1; min-width: 180px; }}
    .device-search-wrap select {{ flex: 1.4; min-width: 240px; }}
    .compat-tags {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 10px; }}
    .compat-tag {{
      font-size: 0.74rem; padding: 3px 9px; border-radius: 6px;
      background: var(--surface-2); color: var(--muted); border: 1px solid var(--border);
    }}
    .guide-box {{
      background: rgba(11, 13, 18, 0.65);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px 16px;
    }}
    .guide-meta {{
      display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 8px; font-size: 0.8rem;
    }}
    .guide-meta span {{
      background: var(--surface-2); padding: 2px 9px; border-radius: 6px; color: var(--accent-2); font-weight: 600;
    }}
    .guide-meta span.direct {{ color: var(--ok); }}
    .guide-box p {{ font-size: 0.88rem; color: #d5dceb; }}

    .filter-bar {{
      display: flex; justify-content: space-between; align-items: center;
      gap: 12px; flex-wrap: wrap; margin-bottom: 22px;
    }}
    .cats {{ display: flex; gap: 8px; flex-wrap: wrap; }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(255px, 1fr));
      gap: 20px;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 18px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
      transition: transform 0.16s ease, border-color 0.16s ease;
    }}
    .card:hover {{ transform: translateY(-3px); border-color: #465478; }}
    .thumb-box {{
      background: #07080b;
      aspect-ratio: 1 / 1;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 14px;
      position: relative;
      cursor: pointer;
    }}
    .thumb-box.framed-mode {{ background: #ffffff; padding: 0; }}
    .thumb-box img {{
      max-width: 100%; max-height: 100%;
      object-fit: contain;
      transition: all 0.2s ease;
    }}
    .lang-badges {{
      position: absolute; top: 10px; right: 10px; display: flex; gap: 4px;
    }}
    .lang-badge {{
      font-size: 0.68rem; font-weight: 700; padding: 2px 7px; border-radius: 6px;
      background: rgba(15, 18, 26, 0.82); color: #fff; border: 1px solid rgba(255,255,255,0.16);
    }}
    .card-body {{ padding: 15px 16px 16px; display: flex; flex-direction: column; flex: 1; }}
    .card-cat {{ font-size: 0.72rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.05em; }}
    .card-title {{ font-size: 1.08rem; font-weight: 700; margin: 2px 0 6px; }}
    .card-desc {{ font-size: 0.82rem; color: var(--muted); flex: 1; margin-bottom: 14px; }}
    .card-actions {{ display: flex; gap: 8px; }}
    .btn-primary {{
      flex: 1; text-align: center; text-decoration: none;
      background: var(--accent); color: #0b0d12; font-weight: 700; font-size: 0.84rem;
      padding: 8px 10px; border-radius: 9px; border: none; cursor: pointer;
    }}
    .btn-secondary {{
      background: var(--surface-2); color: var(--text); font-size: 0.82rem;
      padding: 8px 11px; border-radius: 9px; border: 1px solid var(--border);
    }}

    .modal-backdrop {{
      position: fixed; inset: 0; background: rgba(5, 7, 11, 0.82);
      backdrop-filter: blur(8px);
      display: none; align-items: center; justify-content: center;
      z-index: 100; padding: 20px;
    }}
    .modal-backdrop.open {{ display: flex; }}
    .modal {{
      background: var(--surface); border: 1px solid var(--border);
      border-radius: 22px; max-width: 820px; width: 100%;
      padding: 26px; display: grid; grid-template-columns: 320px 1fr; gap: 26px;
      position: relative;
    }}
    @media (max-width: 740px) {{ .modal {{ grid-template-columns: 1fr; }} }}
    .bezel-stage {{
      background: #06070a; border: 1px solid var(--border); border-radius: 18px;
      min-height: 330px; display: flex; flex-direction: column;
      align-items: center; justify-content: center; padding: 20px;
    }}
    .watch-bezel {{
      border: 6px solid #2b3244;
      box-shadow: 0 18px 45px rgba(0,0,0,0.7), inset 0 0 0 2px #000;
      overflow: hidden; background: #000;
      display: flex; align-items: center; justify-content: center;
      transition: all 0.25s ease;
    }}
    .watch-bezel img {{ width: 100%; height: 100%; object-fit: contain; }}
    .watch-bezel.aod-sim img {{ filter: brightness(0.55) contrast(1.08); }}
    pre.cli-box {{
      background: #090b10; border: 1px solid var(--border); border-radius: 10px;
      padding: 11px 13px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 0.78rem; color: #a5f3fc; overflow-x: auto; margin-top: 10px;
    }}
    .close-btn {{
      position: absolute; top: 16px; right: 16px;
      background: var(--surface-2); border-radius: 50%; width: 34px; height: 34px;
      display: flex; align-items: center; justify-content: center; padding: 0;
    }}
  </style>
</head>
<body>
  <header>
    <div class="container topbar">
      <div class="brand">
        <span class="brand-dot"></span>
        <h1>Klokfaces</h1>
        <span class="badge-pill" id="zeroStoreBadge">Doğrudan Kurulum · Açık Kaynak</span>
      </div>
      <div class="controls-row">
        <button id="viewAutoBtn" class="active" onclick="setPreviewMode('auto')">Auto</button>
        <button id="viewRoundBtn" onclick="setPreviewMode('round')">Round</button>
        <button id="viewRectBtn" onclick="setPreviewMode('rect')">Rect</button>
        <button id="viewPillBtn" onclick="setPreviewMode('pill')">Pill</button>
        <button id="uiLangTr" class="active" onclick="setUiLang('tr')">TR</button>
        <button id="uiLangEn" onclick="setUiLang('en')">EN</button>
      </div>
    </div>
  </header>

  <main class="container">
    <section class="hero">
      <h2 id="heroTitle">95 Özel Tasarım Kadran, 166+ Akıllı Saat</h2>
      <p id="heroSub">{catalog_data['total_faces']} özel tasarım kadranı {catalog_data['total_ecosystems']} ekosistemde ({catalog_data['total_compatible_models']}+ model: Xiaomi, Redmi, POCO, Amazfit, Huawei, Honor, Wear OS, WatchMaker/Tizen, Apple Watch, Garmin, Pebble, Bangle.js, AsteroidOS ve Web) doğrudan yükleyin.</p>
      <div class="stats">
        <div class="stat-card"><div class="num" id="statFaces">{catalog_data['total_faces']}</div><div class="lbl" id="lblFaces">Özel Kadran ({catalog_data['total_variants']} EN/TR)</div></div>
        <div class="stat-card"><div class="num" id="statModels">{catalog_data['total_compatible_models']}+</div><div class="lbl" id="lblModels">Desteklenen Saat Modeli</div></div>
        <div class="stat-card"><div class="num" id="statProfiles">{catalog_data['total_targets']}</div><div class="lbl" id="lblProfiles">Aktif Profil ({catalog_data['total_ecosystems']} Ekosistem)</div></div>
        <div class="stat-card"><div class="num">15</div><div class="lbl" id="lblFee">Hazır Dil + Özel Metin</div></div>
      </div>
    </section>

    <section class="device-panel">
      <div class="device-picker-col">
        <label id="lblPickWatch">1. Saatinizi Seçin ({catalog_data['total_compatible_models']}+ Model)</label>
        <div class="device-search-wrap">
          <input type="text" id="modelSearch" placeholder="Model ara: Galaxy Watch 6, GTR 4, Redmi Watch 5, Mi Band 9..." oninput="filterDevices()" />
          <select id="deviceSelect" onchange="onDeviceChange()"></select>
        </div>
        <div class="compat-tags" id="compatTags"></div>
      </div>
      <div class="guide-box">
        <div class="guide-meta" id="deviceMeta"></div>
        <p id="deviceGuide"></p>
      </div>
    </section>

    <div class="filter-bar">
      <div class="cats" id="categoryTabs"></div>
      <div>
        <select id="faceLangSelect" onchange="renderGrid()">
          <option value="tr">Kadran Dili: Türkçe (varsa TR)</option>
          <option value="en">Watchface Locale: English</option>
        </select>
      </div>
    </div>

    <section class="grid" id="facesGrid"></section>
  </main>

  <div class="modal-backdrop" id="simModal" onclick="if(event.target===this)closeModal()">
    <div class="modal">
      <button class="close-btn" onclick="closeModal()">✕</button>
      <div class="bezel-stage">
        <div class="watch-bezel" id="simBezel"><img id="simImg" src="" alt="preview" /></div>
        <div style="margin-top:14px; display:flex; gap:8px;">
          <button id="btnSimAct" class="active" onclick="setSimAod(false)">Active</button>
          <button id="btnSimAod" onclick="setSimAod(true)">OLED AOD</button>
        </div>
      </div>
      <div>
        <div class="card-cat" id="modCat"></div>
        <h3 style="font-size:1.5rem; margin:4px 0 8px;" id="modTitle"></h3>
        <p style="color:var(--muted); font-size:0.9rem; margin-bottom:14px;" id="modDesc"></p>
        <div class="guide-box" style="margin-bottom:14px;">
          <div class="guide-meta" id="modTargetMeta"></div>
          <p id="modTargetGuide"></p>
        </div>
        <div id="modDownloadArea" style="margin-bottom:10px;"></div>
        <div style="font-size:0.78rem; color:var(--muted);" id="lblCliBuild">Yerel Tek Komutla Üretim & Kurulum:</div>
        <pre class="cli-box" id="modCliCmd"></pre>
      </div>
    </div>
  </div>

  <script>
    const CATALOG = {embedded_json};
    let uiLang = 'tr';
    let previewMode = 'auto';
    let activeCategory = 'ALL';
    let selectedDeviceId = CATALOG.devices[1] ? CATALOG.devices[1].id : CATALOG.devices[0].id;
    let currentModalFace = null;

    const I18N = {{
      tr: {{
        badge: 'Doğrudan Kurulum · Açık Kaynak',
        viewAuto: 'Oto',
        viewRound: 'Yuvarlak',
        viewRect: 'Kare',
        viewPill: 'Bant',
        heroTitle: '95 Özel Tasarım Kadran, 166+ Akıllı Saat',
        heroSub: CATALOG.total_faces + ' özel tasarım kadranı ' + CATALOG.total_ecosystems + ' ekosistemde (' + CATALOG.total_compatible_models + '+ model: Xiaomi, Redmi, POCO, Amazfit, Huawei, Honor, Wear OS, WatchMaker/Tizen, Apple Watch, Garmin, Pebble, Bangle.js, AsteroidOS ve Web) doğrudan yükleyin.',
        lblFaces: 'Özel Kadran (' + CATALOG.total_variants + ' EN/TR)',
        lblModels: 'Desteklenen Saat Modeli',
        lblProfiles: 'Aktif Profil (' + CATALOG.total_ecosystems + ' Ekosistem)',
        lblFee: 'Hazır Dil + Özel Metin',
        lblPickWatch: '1. Saatinizi Seçin (' + CATALOG.total_compatible_models + '+ Model)',
        searchPh: 'Model ara: Galaxy Watch 6, GTR 4, Redmi Watch 5, Mi Band 9...',
        allCats: 'Tümü (' + CATALOG.total_faces + ')',
        previewBtn: 'Saatinde Gör & İndir',
        directTier: 'Doğrudan Kurulabilir Paket',
        bundleTier: 'Yerel Derlenebilir Proje Paketi',
        downloadPkg: 'Paketi İndir',
        buildViaCli: 'Bu hedef için paketi aşağıdaki tek komutla saniyeler içinde üretin:',
        lblCliBuild: 'Yerel Tek Komutla Üretim & Kurulum:'
      }},
      en: {{
        badge: 'Direct Install · Open Source',
        viewAuto: 'Auto',
        viewRound: 'Round',
        viewRect: 'Rect',
        viewPill: 'Pill',
        heroTitle: '95 Curated Watchfaces for 166+ Smartwatches',
        heroSub: 'Sideload all ' + CATALOG.total_faces + ' curated watchfaces across ' + CATALOG.total_ecosystems + ' ecosystems (' + CATALOG.total_compatible_models + '+ models: Xiaomi, Redmi, POCO, Amazfit, Huawei, Honor, Wear OS, WatchMaker/Tizen, Apple Watch, Garmin, Pebble, Bangle.js, AsteroidOS, and Web).',
        lblFaces: 'Curated Faces (' + CATALOG.total_variants + ' EN/TR)',
        lblModels: 'Compatible Watch Models',
        lblProfiles: 'Active Profiles (' + CATALOG.total_ecosystems + ' Ecosystems)',
        lblFee: 'Built-in Languages + Custom',
        lblPickWatch: '1. Choose Your Smartwatch (' + CATALOG.total_compatible_models + '+ Models)',
        searchPh: 'Search watch: Galaxy Watch 6, Pixel Watch, Balance, Redmi Watch 5...',
        allCats: 'All (' + CATALOG.total_faces + ')',
        previewBtn: 'Simulate & Get Face',
        directTier: 'Direct Sideload Binary',
        bundleTier: 'Local Buildable Bundle',
        downloadPkg: 'Download Package',
        buildViaCli: 'Generate this package locally in seconds with one command:',
        lblCliBuild: 'One-Command Local Build & Sideload:'
      }}
    }};

    function getSelectedDevice() {{
      return CATALOG.devices.find(d => d.id === selectedDeviceId) || CATALOG.devices[0];
    }}

    function setUiLang(lang) {{
      uiLang = lang;
      document.getElementById('uiLangTr').classList.toggle('active', lang === 'tr');
      document.getElementById('uiLangEn').classList.toggle('active', lang === 'en');
      const t = I18N[lang];
      document.getElementById('zeroStoreBadge').textContent = t.badge;
      document.getElementById('viewAutoBtn').textContent = t.viewAuto;
      document.getElementById('viewRoundBtn').textContent = t.viewRound;
      document.getElementById('viewRectBtn').textContent = t.viewRect;
      document.getElementById('viewPillBtn').textContent = t.viewPill;
      document.getElementById('heroTitle').textContent = t.heroTitle;
      document.getElementById('heroSub').textContent = t.heroSub;
      document.getElementById('lblFaces').textContent = t.lblFaces;
      document.getElementById('lblModels').textContent = t.lblModels;
      document.getElementById('lblProfiles').textContent = t.lblProfiles;
      document.getElementById('lblFee').textContent = t.lblFee;
      document.getElementById('lblPickWatch').textContent = t.lblPickWatch;
      document.getElementById('modelSearch').placeholder = t.searchPh;
      document.getElementById('lblCliBuild').textContent = t.lblCliBuild;
      renderDeviceDetails();
      renderCategories();
      renderGrid();
    }}

    function setPreviewMode(mode) {{
      previewMode = mode;
      document.getElementById('viewAutoBtn').classList.toggle('active', mode === 'auto');
      document.getElementById('viewRoundBtn').classList.toggle('active', mode === 'round');
      document.getElementById('viewRectBtn').classList.toggle('active', mode === 'rect');
      document.getElementById('viewPillBtn').classList.toggle('active', mode === 'pill');
      renderGrid();
    }}

    function resolvePreviewUrl(face, dev) {{
      const shape = previewMode === 'auto' ? dev.shape : previewMode;
      if (shape === 'round') return face.round_url;
      if (shape === 'pill') return face.pill_url;
      return face.rect_url;
    }}

    function populateDeviceSelect(filterText = '') {{
      const sel = document.getElementById('deviceSelect');
      const q = filterText.trim().toLowerCase();
      sel.innerHTML = '';
      const filtered = CATALOG.devices.filter(d => {{
        if (!q) return true;
        const hay = (d.brand + ' ' + d.model + ' ' + d.compatible_models.join(' ') + ' ' + d.exporter).toLowerCase();
        return hay.includes(q);
      }});
      filtered.forEach(d => {{
        const opt = document.createElement('option');
        opt.value = d.id;
        opt.textContent = `[${{d.brand}}] ${{d.model}} — ${{d.width}}×${{d.height}} (${{d.package_ext}})`;
        sel.appendChild(opt);
      }});
      if (filtered.some(d => d.id === selectedDeviceId)) {{
        sel.value = selectedDeviceId;
      }} else if (filtered.length > 0) {{
        selectedDeviceId = filtered[0].id;
        sel.value = selectedDeviceId;
      }}
      renderDeviceDetails();
      renderGrid();
    }}

    function filterDevices() {{
      populateDeviceSelect(document.getElementById('modelSearch').value);
    }}

    function onDeviceChange() {{
      selectedDeviceId = document.getElementById('deviceSelect').value;
      renderDeviceDetails();
      renderGrid();
    }}

    function renderDeviceDetails() {{
      const dev = getSelectedDevice();
      const t = I18N[uiLang];
      const tierLbl = dev.delivery_tier === 'direct-binary' ? t.directTier : t.bundleTier;
      const tierCls = dev.delivery_tier === 'direct-binary' ? 'direct' : '';
      document.getElementById('deviceMeta').innerHTML =
        `<span class="${{tierCls}}">${{tierLbl}}</span>` +
        `<span>${{dev.width}}×${{dev.height}} · ${{dev.shape.toUpperCase()}}</span>` +
        `<span>${{dev.package_ext}}</span>` +
        `<span>${{dev.aod_supported ? 'OLED AOD' : 'LCD/MIP'}}</span>`;
      document.getElementById('deviceGuide').textContent =
        uiLang === 'tr' ? dev.install_guide_tr : dev.install_guide_en;
      document.getElementById('compatTags').innerHTML =
        dev.compatible_models.map(m => `<span class="compat-tag">${{m}}</span>`).join('');
    }}

    function renderCategories() {{
      const cats = ['ALL', ...new Set(CATALOG.faces.map(f => f.category))];
      const el = document.getElementById('categoryTabs');
      el.innerHTML = cats.map(c => {{
        const lbl = c === 'ALL' ? I18N[uiLang].allCats : c;
        const cls = c === activeCategory ? 'active' : '';
        return `<button class="${{cls}}" onclick="activeCategory='${{c}}';renderCategories();renderGrid();">${{lbl}}</button>`;
      }}).join('');
    }}

    function resolveFaceLang(face) {{
      const pref = document.getElementById('faceLangSelect').value;
      return (pref === 'tr' && face.langs.includes('tr')) ? 'tr' : 'en';
    }}

    function renderGrid() {{
      const dev = getSelectedDevice();
      const t = I18N[uiLang];
      const grid = document.getElementById('facesGrid');
      const items = CATALOG.faces.filter(f => activeCategory === 'ALL' || f.category === activeCategory);
      grid.innerHTML = items.map(f => {{
        const imgUrl = resolvePreviewUrl(f, dev);
        const desc = uiLang === 'tr' ? f.summary_tr : f.summary_en;
        const effLang = resolveFaceLang(f);
        const pkgKey = `${{dev.id}}:${{f.slug}}_${{effLang}}`;
        const pkgUrl = CATALOG.packages[pkgKey];
        const badges = f.langs.map(l => `<span class="lang-badge">${{l.toUpperCase()}}</span>`).join('');
        const dlBadge = pkgUrl ? ` · ${{dev.package_ext}}` : '';
        return `
          <article class="card">
            <div class="thumb-box" onclick="openModal('${{f.slug}}')">
              <div class="lang-badges">${{badges}}</div>
              <img src="${{imgUrl}}" alt="${{f.title}}" loading="lazy" />
            </div>
            <div class="card-body">
              <div class="card-cat">${{f.category}}</div>
              <div class="card-title">${{f.title}}</div>
              <div class="card-desc">${{desc}}</div>
              <div class="card-actions">
                <button class="btn-primary" onclick="openModal('${{f.slug}}')">${{t.previewBtn}}${{dlBadge}}</button>
              </div>
            </div>
          </article>
        `;
      }}).join('');
    }}

    function openModal(slug) {{
      const face = CATALOG.faces.find(f => f.slug === slug);
      const dev = getSelectedDevice();
      if (!face) return;
      currentModalFace = face;
      const t = I18N[uiLang];
      const effLang = resolveFaceLang(face);

      document.getElementById('modCat').textContent = face.category;
      document.getElementById('modTitle').textContent = `${{face.title}} (${{effLang.toUpperCase()}})`;
      document.getElementById('modDesc').textContent = uiLang === 'tr' ? face.summary_tr : face.summary_en;
      document.getElementById('simImg').src = resolvePreviewUrl(face, dev);

      // Match watch bezel proportions & corner radius
      const bezel = document.getElementById('simBezel');
      bezel.classList.remove('aod-sim');
      document.getElementById('btnSimAct').classList.add('active');
      document.getElementById('btnSimAod').classList.remove('active');
      const maxDim = 236;
      const ratio = Math.min(maxDim / dev.width, maxDim / dev.height);
      const bw = Math.round(dev.width * ratio);
      const bh = Math.round(dev.height * ratio);
      bezel.style.width = bw + 'px';
      bezel.style.height = bh + 'px';
      bezel.style.borderRadius = dev.shape === 'round' ? '50%' : Math.round(dev.corner_radius * ratio) + 'px';

      document.getElementById('modTargetMeta').innerHTML =
        `<span>${{dev.model}}</span><span>${{dev.width}}×${{dev.height}}</span><span>${{dev.package_ext}}</span>`;
      document.getElementById('modTargetGuide').textContent =
        uiLang === 'tr' ? dev.install_guide_tr : dev.install_guide_en;

      const pkgKey = `${{dev.id}}:${{face.slug}}_${{effLang}}`;
      const pkgUrl = CATALOG.packages[pkgKey];
      const dlArea = document.getElementById('modDownloadArea');
      if (pkgUrl) {{
        dlArea.innerHTML = `<a class="btn-primary" style="display:inline-block;padding:10px 18px;" href="${{pkgUrl}}" download>⬇ ${{t.downloadPkg}} (${{dev.package_ext}})</a>`;
      }} else {{
        dlArea.innerHTML = `<div style="font-size:0.82rem;color:var(--accent-2);">${{t.buildViaCli}}</div>`;
      }}

      let cmd = `python3 -m klokfaces build --face ${{face.slug}} --target ${{dev.id}} --lang ${{effLang}}`;
      if (dev.exporter === 'zepp-zpk') {{
        cmd += `\\npython3 -m klokfaces serve-zepp --file dist/packages/${{dev.id}}/${{face.slug}}_${{effLang}}/${{face.slug}}_${{effLang}}_${{dev.id}}.zpk`;
      }} else if (dev.exporter === 'miwtool-bin') {{
        const bf = effLang === 'tr' ? `${{face.slug}}_tr.bin` : `${{face.slug}}.bin`;
        cmd += `\\npython3 -m klokfaces upload --file dist/packages/${{dev.id}}/${{face.slug}}_${{effLang}}/${{bf}}`;
      }}
      document.getElementById('modCliCmd').textContent = cmd;
      document.getElementById('simModal').classList.add('open');
    }}

    function setSimAod(isAod) {{
      document.getElementById('simBezel').classList.toggle('aod-sim', isAod);
      document.getElementById('btnSimAct').classList.toggle('active', !isAod);
      document.getElementById('btnSimAod').classList.toggle('active', isAod);
    }}

    function closeModal() {{
      document.getElementById('simModal').classList.remove('open');
    }}

    document.getElementById('statFaces').textContent = CATALOG.total_faces;
    document.getElementById('statModels').textContent = CATALOG.total_compatible_models + '+';
    document.getElementById('statProfiles').textContent = CATALOG.total_targets;
    populateDeviceSelect();
    renderCategories();
    renderGrid();
  </script>
</body>
</html>
"""
