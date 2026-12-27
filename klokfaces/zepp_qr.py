"""
Local Zero-Account Zepp OS (`.zpk`) QR Sideload Server.

Hosts a compiled `.zpk` file on the local Wi-Fi LAN and renders a scannable QR code
in the terminal (+ saves `qr_install.png`) compatible with the official Zepp mobile
app's hidden Developer Mode scanner (`Device -> General -> Developer Mode -> Watch Face -> + -> Scan`).
"""

from __future__ import annotations

import functools
import http.server
import io
import socket
from pathlib import Path

import qrcode


def detect_lan_ip() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.168.1.1", 80))
            return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"


def build_zepp_qr_payload(http_zpk_url: str) -> str:
    """Format URL accepted by Zepp App Developer Mode Watchface QR scanner."""
    return f"zepp://watchface/install?url={http_zpk_url}"


def render_qr_ascii_and_png(payload: str, png_out: Path) -> str:
    qr = qrcode.QRCode(border=2)
    qr.add_data(payload)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    png_out.parent.mkdir(parents=True, exist_ok=True)
    img.save(png_out)

    buf = io.StringIO()
    qr.print_ascii(out=buf, invert=True)
    return buf.getvalue()


def serve_zpk_with_qr(zpk_path: Path, host_ip: str | None = None, port: int = 8765) -> None:
    if not zpk_path.is_file():
        raise FileNotFoundError(f".zpk file not found: {zpk_path}")

    ip = host_ip or detect_lan_ip()
    http_url = f"http://{ip}:{port}/{zpk_path.name}"
    qr_png = zpk_path.parent / f"{zpk_path.stem}_qr.png"
    ascii_qr = render_qr_ascii_and_png(http_url, qr_png)

    print("\n" + "=" * 72)
    print(f"  Klokfaces — Amazfit / Zepp OS Mağazasız QR Kurulum Sunucusu")
    print("=" * 72)
    print(f"  Dosya    : {zpk_path}")
    print(f"  LAN URL  : {http_url}")
    print(f"  QR PNG   : {qr_png}")
    print("-" * 72)
    print("  1) Telefonda Zepp uygulamasını açın (bilgisayar ile aynı Wi-Fi ağında).")
    print("  2) Profil -> Ayarlar -> Hakkında -> Zepp logosuna 7 kez dokunun (Geliştirici Modu).")
    print("  3) Cihaz -> Genel -> Geliştirici Modu -> Watch Face -> '+' -> Scan ile aşağıdaki QR'ı okutun:")
    print(ascii_qr)
    print("  Durdurmak için Ctrl+C tuşlarına basın.\n")

    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(zpk_path.parent))
    with http.server.ThreadingHTTPServer(("0.0.0.0", port), handler) as httpd:
        httpd.serve_forever()
