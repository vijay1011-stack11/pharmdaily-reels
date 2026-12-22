"""Shared cover generator: one frame of the reel + a title overlay -> cover.png.

Every format used to carry its own cover script that did the same four things:
open the scene, draw one frame, hide the captions/progress bar, stack a title on top.
Now an episode just describes its cover in script.yaml:

    cover:
      t: 4.3                         # which frame to draw (seconds)
      hide: [cap, prog]              # element ids to hide on the cover
      title: "Which drug<br>causes *this?*"    # *word* = accent colour
      badge: DRUG OF THE DAY         # optional pill under the title
      chips: [[GA, "#ff6b5b", "#fff"], [LA, "#4fd2ff", "#0b2649"]]   # optional
      style: card                    # preset below; any field can be overridden:
      # style: {preset: blueprint, top: 1400, size: 140}

Scenes that build their own cover (Blocky's coverRender) use `call` instead of t:

    cover:
      call: coverRender()

Output: <episode>/cover.png (1080x1920) and cover_grid.png, the 3:4 centre crop
Instagram shows on the profile grid, to check nothing important is cut off.
"""
from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any

from core.render import H, W, open_scene

STYLES: dict[str, dict[str, Any]] = {
    # Drug of the Day / Q&A / Split / GTD card look
    "card": dict(font="Poppins, sans-serif", weight=800, size=92, color="#fff", accent="#2cd2bf",
                 stroke="", top=1350, badge_color="#2cd2bf", badge_font="Poppins, sans-serif"),
    # Wiring: condensed poster type with an outline
    "blueprint": dict(font="Anton, sans-serif", weight=400, size=150, color="#fff", accent="#4fd2ff",
                      stroke="10px #04112a", top=1380, badge_color="#4fd2ff",
                      badge_font="'DejaVu Sans Mono', monospace"),
}
GRID = (W, W * 4 // 3)   # 1080x1440, centred


def _accent(text: str, colour: str) -> str:
    return re.sub(r"\*(.+?)\*", rf'<span style="color:{colour}">\1</span>', text)


def overlay_js(spec: dict[str, Any]) -> str:
    """JS that hides the listed elements and adds the title block."""
    st = dict(STYLES["card"])
    s = spec.get("style", "card")
    if isinstance(s, str):
        st.update(STYLES[s])
    else:
        st.update(STYLES[s.get("preset", "card")])
        st.update({k: v for k, v in s.items() if k != "preset"})

    html = ""
    if spec.get("title"):
        stroke = (f"-webkit-text-stroke:{st['stroke']};paint-order:stroke fill;" if st["stroke"] else "")
        html += (f'<div style="font-family:{st["font"]};font-weight:{st["weight"]};font-size:{st["size"]}px;'
                 f'line-height:1.05;color:{st["color"]};letter-spacing:-1px;{stroke}">'
                 f'{_accent(spec["title"], st["accent"])}</div>')
    if spec.get("badge"):
        html += (f'<div style="margin-top:18px;display:inline-block;border:3px solid {st["badge_color"]};'
                 f'color:{st["badge_color"]};border-radius:999px;padding:10px 34px;font:700 34px {st["badge_font"]};'
                 f'letter-spacing:6px">{spec["badge"]}</div>')
    if spec.get("chips"):
        chips = "".join(f'<span style="padding:10px 30px;border-radius:40px;background:{bg};color:{fg}">{t}</span>'
                        for t, bg, fg in spec["chips"])
        html += (f'<div style="margin-top:24px;display:flex;gap:24px;justify-content:center;'
                 f'font:700 38px {st["badge_font"]};letter-spacing:3px">{chips}</div>')

    return f"""(() => {{
  for (const id of {json.dumps(spec.get("hide", []))}) {{
    const el = document.getElementById(id); if (el) el.style.display = 'none';
  }}
  const html = {json.dumps(html, ensure_ascii=False)};
  if (!html) return;
  const d = document.createElement('div');
  d.style.cssText = 'position:absolute;left:0;right:0;top:{st["top"]}px;text-align:center;z-index:999';
  d.innerHTML = html;
  (document.getElementById('stage') || document.getElementById('wrap') || document.body).appendChild(d);
}})()"""


async def _cover(scene: Path, cfg: dict[str, Any], spec: dict[str, Any], out: Path, webgl: bool, root: Path) -> None:
    async with open_scene(scene, cfg, webgl=webgl, root=root) as (page, fn):
        await page.evaluate(spec["call"] if "call" in spec else f"{fn}({spec.get('t', 0)})")
        await page.evaluate(overlay_js(spec))
        await page.evaluate("document.fonts.ready")
        await page.screenshot(path=str(out))
        gw, gh = GRID
        await page.screenshot(path=str(out.with_name(out.stem + "_grid.png")),
                              clip={"x": 0, "y": (H - gh) / 2, "width": gw, "height": gh})


def cover(folder: str | Path, spec: dict[str, Any], out: str | Path | None = None, *,
          webgl: bool = False, root: str | Path | None = None) -> Path:
    """Draw the cover for the episode in `folder` (needs scene.html and cfg.json)."""
    folder = Path(folder).resolve()
    cfg_path = folder / "cfg.json"
    if not cfg_path.exists():
        raise FileNotFoundError(f"{cfg_path} missing: build the voice first (--voice-only)")
    out = Path(out).resolve() if out else folder / "cover.png"
    asyncio.run(_cover(folder / "scene.html", json.loads(cfg_path.read_text(encoding="utf-8")), spec,
                       out, webgl, Path(root).resolve() if root else folder))
    print(f"cover -> {out}")
    return out
