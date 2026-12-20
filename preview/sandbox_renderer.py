from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Tuple

from preview.live_preview_core import LivePreviewEvent, PreviewKind

DANGEROUS_TAG_RE = re.compile(
    r"<\s*(?:script|iframe|object|embed|form|meta|link|base)[^>]*>.*?<\s*/\s*(?:script|iframe|object|embed|form)\s*>|"
    r"<\s*(?:script|iframe|object|embed|meta|link|base)[^>]*/?\s*>",
    re.IGNORECASE | re.DOTALL,
)
EVENT_HANDLER_RE = re.compile(r"\bon[a-z]+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", re.IGNORECASE)
JS_PROTO_RE = re.compile(r"javascript\s*:", re.IGNORECASE)


@dataclass
class RenderedPreviewDocument:
    session_id: str
    event_id: int
    preview_kind: PreviewKind
    html_document: str
    iframe_sandbox_attr: str
    csp_header: str
    watermarked: bool


class SandboxedPreviewRenderer:
    """يحوّل لقطات المحركات العشرة إلى مستند HTML/SVG معزول وآمن للعرض الحي داخل iframe."""

    @staticmethod
    def sanitize_html_fragment(raw_html: str) -> str:
        cleaned = DANGEROUS_TAG_RE.sub("", raw_html)
        cleaned = EVENT_HANDLER_RE.sub("", cleaned)
        cleaned = JS_PROTO_RE.sub("blocked:", cleaned)
        return cleaned

    @staticmethod
    def build_iframe_security(interactive: bool) -> Tuple[str, str]:
        if interactive:
            sandbox_attr = "allow-scripts"
            csp = (
                "default-src 'none'; style-src 'unsafe-inline'; "
                "img-src data: blob:; script-src 'unsafe-inline'; "
                "connect-src 'none'; frame-ancestors 'self';"
            )
        else:
            sandbox_attr = ""
            csp = (
                "default-src 'none'; style-src 'unsafe-inline'; "
                "img-src data:; script-src 'none'; "
                "connect-src 'none'; frame-ancestors 'self';"
            )
        return sandbox_attr, csp

    def _render_floorplan_svg(self, artifact: Dict[str, Any]) -> str:
        rooms: List[Dict[str, Any]] = artifact.get("rooms", [])
        width_m = max(4.0, float(artifact.get("footprint_width_m", 12.0)))
        depth_m = max(4.0, float(artifact.get("footprint_depth_m", 10.0)))
        scale = 40.0
        svg_w = int(width_m * scale) + 40
        svg_h = int(depth_m * scale) + 40

        rects: List[str] = [
            f'<rect x="20" y="20" width="{int(width_m * scale)}" height="{int(depth_m * scale)}" '
            'fill="#f8fafc" stroke="#0f172a" stroke-width="3" rx="6"/>'
        ]
        for idx, room in enumerate(rooms):
            rx = 20 + int(float(room.get("x", (idx % 3) * 3.5)) * scale)
            ry = 20 + int(float(room.get("y", (idx // 3) * 3.5)) * scale)
            rw = max(40, int(float(room.get("w", 3.2)) * scale))
            rh = max(40, int(float(room.get("h", 3.0)) * scale))
            label = html.escape(str(room.get("name", f"غرفة {idx + 1}")))
            rects.append(
                f'<rect x="{rx}" y="{ry}" width="{rw}" height="{rh}" '
                'fill="#e2e8f0" stroke="#334155" stroke-width="1.5"/>'
                f'<text x="{rx + rw // 2}" y="{ry + rh // 2}" text-anchor="middle" '
                f'dominant-baseline="middle" font-size="13" fill="#0f172a">{label}</text>'
            )

        return (
            f'<div class="canvas-wrap"><svg viewBox="0 0 {svg_w} {svg_h}" width="100%" '
            f'style="max-height:460px;background:#ffffff;border-radius:10px;">'
            f'{"".join(rects)}</svg></div>'
        )

    def _render_slide_deck(self, artifact: Dict[str, Any]) -> str:
        slides: List[Dict[str, Any]] = artifact.get("slides", [])
        if not slides:
            title = html.escape(str(artifact.get("title", "جاري بناء الشرائح...")))
            return f'<div class="slide-card"><h2>{title}</h2><p>بانتظار توليد محتوى الشرائح...</p></div>'

        cards: List[str] = []
        for idx, slide in enumerate(slides, start=1):
            stitle = html.escape(str(slide.get("title", f"شريحة {idx}")))
            bullets = slide.get("bullets", [])
            items_html = "".join(f"<li>{html.escape(str(b))}</li>" for b in bullets)
            cards.append(
                f'<section class="slide-card">'
                f'<div class="slide-num">شريحة {idx}</div>'
                f'<h2>{stitle}</h2><ul>{items_html}</ul></section>'
            )
        return f'<div class="deck-grid">{"".join(cards)}</div>'

    def _render_ui_tree(self, artifact: Dict[str, Any]) -> str:
        app_name = html.escape(str(artifact.get("app_name", "NovaPath App")))
        screens: List[Dict[str, Any]] = artifact.get("screens", [])
        widgets_html: List[str] = []
        for scr in screens:
            sname = html.escape(str(scr.get("name", "الشاشة الرئيسية")))
            comps = scr.get("widgets", [])
            comp_tags = "".join(f'<div class="ui-chip">{html.escape(str(c))}</div>' for c in comps)
            widgets_html.append(f'<div class="phone-screen"><h3>{sname}</h3>{comp_tags}</div>')
        body = "".join(widgets_html) or '<div class="phone-screen"><p>جاري تجهيز واجهات Flutter...</p></div>'
        return f'<div class="phone-frame"><header class="phone-bar">{app_name}</header>{body}</div>'

    def _render_generic_body(self, event: LivePreviewEvent) -> str:
        artifact = event.partial_artifact
        if event.preview_kind == "svg_vector":
            return self._render_floorplan_svg(artifact)
        if event.preview_kind == "slide_deck":
            return self._render_slide_deck(artifact)
        if event.preview_kind == "ui_tree":
            return self._render_ui_tree(artifact)
        if event.preview_kind == "sandbox_html" and isinstance(artifact.get("html"), str):
            return self.sanitize_html_fragment(artifact["html"])

        summary = html.escape(str(artifact.get("summary", event.message_ar)))
        keys_html = "".join(
            f"<li><strong>{html.escape(str(k))}:</strong> {html.escape(str(v))}</li>"
            for k, v in list(artifact.items())[:12]
        )
        return f'<div class="generic-card"><h2>{summary}</h2><ul>{keys_html}</ul></div>'

    def render(self, event: LivePreviewEvent) -> RenderedPreviewDocument:
        sandbox_attr, csp = self.build_iframe_security(event.interactive)
        body_html = self._render_generic_body(event)
        stage_label = html.escape(event.stage)
        msg = html.escape(event.message_ar)

        watermark_layer = (
            '<div class="np-watermark">NovaPath Live Preview • Base Tier</div>'
            if event.watermarked
            else ""
        )

        doc = f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
  <meta charset="utf-8" />
  <meta http-equiv="Content-Security-Policy" content="{html.escape(csp)}" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <style>
    body {{ margin:0; font-family: system-ui, sans-serif; background:#0f172a; color:#f8fafc; padding:16px; }}
    .status-bar {{ display:flex; justify-content:space-between; align-items:center; background:#1e293b; padding:10px 14px; border-radius:10px; margin-bottom:14px; font-size:13px; }}
    .progress-track {{ width:100%; height:6px; background:#334155; border-radius:999px; overflow:hidden; margin-bottom:14px; }}
    .progress-fill {{ width:{event.progress_pct}%; height:100%; background:#38bdf8; transition:width .25s ease; }}
    .slide-card, .generic-card {{ background:#1e293b; border:1px solid #334155; border-radius:12px; padding:16px; margin-bottom:12px; }}
    .slide-num {{ font-size:12px; color:#38bdf8; margin-bottom:6px; }}
    .phone-frame {{ max-width:340px; margin:0 auto; background:#1e293b; border:4px solid #475569; border-radius:24px; overflow:hidden; }}
    .phone-bar {{ background:#0284c7; padding:12px; text-align:center; font-weight:700; }}
    .phone-screen {{ padding:14px; border-bottom:1px solid #334155; }}
    .ui-chip {{ background:#334155; padding:8px 10px; border-radius:8px; margin:6px 0; font-size:13px; }}
    .np-watermark {{ position:fixed; inset:0; display:flex; align-items:center; justify-content:center; pointer-events:none; font-size:28px; font-weight:700; color:rgba(255,255,255,0.14); transform:rotate(-22deg); user-select:none; }}
  </style>
</head>
<body>
  <div class="status-bar">
    <span>المرحلة: <strong>{stage_label}</strong> — {msg}</span>
    <span>{event.progress_pct}%</span>
  </div>
  <div class="progress-track"><div class="progress-fill"></div></div>
  <main>{body_html}</main>
  {watermark_layer}
</body>
</html>"""

        return RenderedPreviewDocument(
            session_id=event.session_id,
            event_id=event.event_id,
            preview_kind=event.preview_kind,
            html_document=doc,
            iframe_sandbox_attr=sandbox_attr,
            csp_header=csp,
            watermarked=event.watermarked,
        )
