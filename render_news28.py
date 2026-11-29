#!/usr/bin/env python3
"""Render The Global Ledger front page (index.html) to entry.png and verify it.

Steps:
  1. Screenshot index.html at exactly 1024x1024 with headless Chrome.
  2. Check the PNG is 1024x1024 and at most 1 MiB.
  3. Render a second time and require byte-identical output.
  4. Verify the 16 map pins: parse every pin span out of index.html and
     compare its left/top percentages against the equirectangular
     projection of the pin's real longitude/latitude for the 320x170 map
     box (x=(lon+180)*320/360, y=20+(85-lat)*320/360). A pin more than
     1.5 px away from its projected spot fails the build.
  5. Run main.ts twice (MAKEFUN_OUTPUT_DIR=out) and require the sha256 of
     out/entry.png to match the repository entry.png.

Usage: python3 render_news28.py [--only-shoot | --only-pins | --only-main]
Run from the repository directory. Exits non-zero on any failed check.
"""

import hashlib
import re
import struct
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent
CHROME = "/usr/bin/google-chrome"
MAP_W, MAP_H = 320, 170

# name, longitude, latitude — must match the pin order in index.html
PINS = [
    ("1 Riyadh", 46.68, 24.71),
    ("2 Taipei", 121.56, 25.03),
    ("3 Melbourne", 144.96, -37.81),
    ("4 Kyiv", 30.52, 50.45),
    ("5 Moe Bye", 97.08, 19.78),
    ("6 Tirana", 19.82, 41.33),
    ("7 Jerusalem", 35.21, 31.77),
    ("8 Yelizovo", 158.38, 53.17),
    ("9 Asadabad", 71.15, 34.87),
    ("10 Madrid", -3.70, 40.42),
    ("11 Comayagua", -87.65, 14.46),
    ("12 Montevideo", -56.16, -34.90),
    ("13 Manchester", -2.24, 53.48),
    ("14 Zhuhai", 113.58, 22.27),
    ("15 Bologna", 11.34, 44.49),
    ("16 Killington", -72.80, 43.63),
]


def project(lon, lat):
    """Equirectangular projection into the 320x170 map box."""
    x = (lon + 180.0) * 320.0 / 360.0
    y = 20.0 + (85.0 - lat) * 320.0 / 360.0
    return x, y


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def png_size(path):
    """Return (width, height) from a PNG header, or raise."""
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError(f"{path} is not a PNG file")
    width, height = struct.unpack(">II", data[16:24])
    return width, height


def shoot(out_path):
    """Screenshot index.html at 1024x1024 with headless Chrome."""
    url = (REPO / "index.html").as_uri()
    cmd = [
        CHROME,
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        "--hide-scrollbars",
        "--force-device-scale-factor=1",
        "--window-size=1024,1024",
        f"--screenshot={out_path}",
        url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        print("CHROME FAILED:", result.stdout[-2000:], result.stderr[-2000:])
        raise SystemExit(1)
    return out_path


def check_pins():
    """Parse pin spans from index.html and compare with projection."""
    html = (REPO / "index.html").read_text()
    spans = re.findall(
        r'<span class="pin" style="left:([\d.]+)%;top:([\d.]+)%">(\d+)</span>',
        html,
    )
    if len(spans) != len(PINS):
        print(f"PIN COUNT FAIL: found {len(spans)} pins, want {len(PINS)}")
        raise SystemExit(1)
    worst = 0.0
    for (name, lon, lat), (left, top, num) in zip(PINS, spans):
        ex, ey = project(lon, lat)
        px, py = float(left) / 100.0 * MAP_W, float(top) / 100.0 * MAP_H
        err = ((px - ex) ** 2 + (py - ey) ** 2) ** 0.5
        worst = max(worst, err)
        flag = "OK " if err <= 1.5 else "FAIL"
        print(f"  {flag} pin {name}: html=({px:.1f},{py:.1f}) projected=({ex:.1f},{ey:.1f}) err={err:.2f}px")
    print(f"pins: {len(PINS)}/{len(PINS)} parsed, worst error {worst:.2f}px")
    if worst > 1.5:
        print("PIN CHECK FAILED")
        raise SystemExit(1)
    print("PIN CHECK PASSED")


def check_image(path):
    size = Path(path).stat().st_size
    width, height = png_size(path)
    print(f"{path}: {width}x{height}, {size} bytes, sha256 {sha256(path)}")
    if (width, height) != (1024, 1024):
        print(f"SIZE FAIL: want 1024x1024, got {width}x{height}")
        raise SystemExit(1)
    if size > 1048576:
        print(f"SIZE FAIL: {size} bytes is over the 1 MiB limit")
        raise SystemExit(1)
    print("IMAGE CHECK PASSED")


def run_main(out_dir):
    env = {"MAKEFUN_OUTPUT_DIR": str(out_dir), "PATH": "/usr/bin:/bin"}
    result = subprocess.run(
        ["node", "main.ts"],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    print("main.ts:", result.stdout.strip(), result.stderr.strip())
    if result.returncode != 0:
        print("MAIN.TS FAILED")
        raise SystemExit(1)
    produced = Path(out_dir) / "entry.png"
    if not produced.exists():
        print("MAIN.TS FAILED: no entry.png produced")
        raise SystemExit(1)
    return produced


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"
    if mode in ("all", "--only-shoot"):
        first = REPO / "entry.png"
        second = REPO / "out" / "render2.png"
        second.parent.mkdir(exist_ok=True)
        shoot(first)
        check_image(first)
        shoot(second)
        check_image(second)
        if sha256(first) != sha256(second):
            print("DETERMINISM FAIL: two renders differ")
            raise SystemExit(1)
        print(f"DETERMINISM PASSED: two renders identical, sha256 {sha256(first)}")
    if mode in ("all", "--only-pins"):
        check_pins()
    if mode in ("all", "--only-main"):
        out_dir = REPO / "out"
        produced = run_main(out_dir)
        repo_hash = sha256(REPO / "entry.png")
        out_hash = sha256(produced)
        print(f"repo entry.png sha256: {repo_hash}")
        print(f"out  entry.png sha256: {out_hash}")
        if repo_hash != out_hash:
            print("MAIN.TS FAIL: output sha differs from repo entry.png")
            raise SystemExit(1)
        print("MAIN.TS PASSED: output identical to repo entry.png")
        produced2 = run_main(REPO / "out2")
        if sha256(produced2) != repo_hash:
            print("MAIN.TS FAIL: second run differs")
            raise SystemExit(1)
        print("MAIN.TS DETERMINISM PASSED")
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
