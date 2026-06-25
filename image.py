import json
import os
import secrets
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

import requests
from dotenv import load_dotenv
from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError

load_dotenv()

PUBLIC_IMAGE_URL = "https://image.pollinations.ai/prompt"
AUTHENTICATED_IMAGE_URL = "https://gen.pollinations.ai/image"
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")


def _needs_readable_text(prompt: str) -> bool:
    words = [
        "roadmap", "poster", "infographic", "chart", "diagram",
        "flowchart", "mindmap", "banner", "certificate", "resume",
        "menu", "table", "timeline", "presentation", "explain",
        "steps", "guide", "write text", "with text",
    ]
    lower = prompt.lower()
    return any(w in lower for w in words)


def _build_template_prompt(prompt: str) -> str:
    clean = " ".join(prompt.split())
    return (
        f"{clean}. Create only a clean visual template/background. "
        "Leave empty space for text. Use boxes, icons, arrows, sections if needed. "
        "Do not write any readable or unreadable text. "
        "No letters, no words, no captions, no watermark."
    )


def _build_visual_prompt(prompt: str) -> str:
    clean = " ".join(prompt.split())
    return (
        f"{clean}. "
        "Create a beautiful, highly detailed, professional-quality picture. "
        "Cinematic composition, natural lighting, rich colors, sharp focus, "
        "realistic depth, visually coherent, no captions, no text, no watermark."
    )


def _generate_structured_content(prompt: str) -> dict | None:
    system_prompt = (
        "You are a content designer. "
        "Create structured content for an image from the user's request.\n\n"
        "Return ONLY valid JSON. "
        'Example: {"title": "Main Title", "subtitle": "Optional subtitle", '
        '"sections": [{"heading": "Section 1", "items": ["Point 1", "Point 2"]}]}\n\n'
        "Rules:\n"
        "- title: 3-8 words, mandatory\n"
        "- subtitle: up to 15 words, or empty string ''\n"
        "- sections: 2 to 6 sections, each with heading (1-4 words) and 2-5 items\n"
        "- Each item: 2-8 words\n"
        "- No markdown, no code fences, only raw JSON."
    )
    try:
        response = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": "mistral:latest",
                "prompt": f"{system_prompt}\n\nUser: {prompt.strip()}\n\nAssistant:",
                "stream": False,
                "format": "json",
                "options": {"temperature": 0.2, "num_predict": 1024},
            },
            timeout=30,
        )
        response.raise_for_status()
        data = json.loads(response.json()["response"])
        title = str(data.get("title", "")).strip()
        sections = data.get("sections", [])
        valid_sections = [
            {
                "heading": str(s.get("heading", "")).strip(),
                "items": [str(i).strip() for i in s.get("items", []) if str(i).strip()],
            }
            for s in sections
            if isinstance(s, dict) and str(s.get("heading", "")).strip() and s.get("items")
        ]
        if title and valid_sections:
            subtitle = str(data.get("subtitle", "")).strip()
            return {"title": title, "subtitle": subtitle, "sections": valid_sections}
    except Exception:
        pass
    return None


def _fetch_image_bytes(visual_prompt: str) -> bytes:
    api_key = os.getenv("POLLINATIONS_API_KEY", "").strip()
    base_url = AUTHENTICATED_IMAGE_URL if api_key else PUBLIC_IMAGE_URL
    encoded = quote(visual_prompt, safe="")
    url = f"{base_url}/{encoded}"

    params = {
        "width": 1920,
        "height": 1080,
        "model": "flux",
        "seed": secrets.randbelow(1_000_000_000),
        "nologo": "true",
        "enhance": "true",
        "negative": "text, letters, words, captions, watermark, blurry text, unreadable text, misspelled words, distorted text",
    }
    if api_key:
        params["key"] = api_key

    try:
        response = requests.get(
            url,
            params=params,
            headers={
                "Accept": "image/*",
                "User-Agent": "NovaStudio/1.0",
            },
            timeout=180,
        )
        response.raise_for_status()
    except requests.Timeout as exc:
        raise RuntimeError(
            "The image model took too long to respond. Please try again."
        ) from exc
    except requests.RequestException as exc:
        detail = ""
        if exc.response is not None:
            try:
                detail = exc.response.json().get("error", "")
            except (ValueError, AttributeError):
                detail = exc.response.text[:200]
        message = detail or "The image generation service is unavailable."
        raise RuntimeError(message) from exc

    content_type = response.headers.get("content-type", "")
    if not content_type.startswith("image/"):
        raise RuntimeError("The image service returned an invalid response.")

    return response.content


def _load_fonts():
    font_title = None
    font_subtitle = None
    font_heading = None
    font_body = None
    for path in [
        "C:\\Windows\\Fonts\\segoeui.ttf",
        "C:\\Windows\\Fonts\\arial.ttf",
        "C:\\Windows\\Fonts\\calibri.ttf",
    ]:
        try:
            font_title = ImageFont.truetype(path, 48)
            font_subtitle = ImageFont.truetype(path, 30)
            font_heading = ImageFont.truetype(path, 24)
            font_body = ImageFont.truetype(path, 20)
            break
        except (IOError, OSError):
            continue
    return font_title, font_subtitle, font_heading, font_body


def _draw_text_line(draw, text, x, y, font, color, shadow_color=None, max_w=None):
    if max_w:
        words = text.split()
        lines = []
        current = ""
        for w in words:
            test = (current + " " + w).strip()
            tb = draw.textbbox((0, 0), test, font=font)
            tw = tb[2] - tb[0]
            if tw > max_w and current:
                lines.append(current)
                current = w
            else:
                current = test
        if current:
            lines.append(current)
    else:
        lines = [text]

    line_h = font.size + 6
    for li, line in enumerate(lines):
        ly = y + li * line_h
        if shadow_color:
            draw.text((x + 1, ly + 1), line, fill=shadow_color, font=font)
        draw.text((x, ly), line, fill=color, font=font)

    return len(lines) * line_h


def _draw_readable_text(image: Image.Image, content: dict) -> Image.Image:
    draw = ImageDraw.Draw(image)
    W, H = 1920, 1080

    font_title, font_subtitle, font_heading, font_body = _load_fonts()

    title = content["title"]
    subtitle = content.get("subtitle", "")
    sections = content["sections"]

    tb = draw.textbbox((0, 0), title, font=font_title)
    tw = tb[2] - tb[0]
    tx = (W - tw) // 2
    ty = 35
    _draw_text_line(draw, title, tx + 2, ty + 2, font_title, (0, 0, 0, 160))
    _draw_text_line(draw, title, tx, ty, font_title, (220, 220, 240))

    cy = ty + font_title.size + 12
    if subtitle:
        sb = draw.textbbox((0, 0), subtitle, font=font_subtitle)
        sw = sb[2] - sb[0]
        sx = (W - sw) // 2
        _draw_text_line(draw, subtitle, sx + 1, cy + 1, font_subtitle, (0, 0, 0, 120))
        _draw_text_line(draw, subtitle, sx, cy, font_subtitle, (180, 180, 200))
        cy += font_subtitle.size + 20
    else:
        cy += 16

    n_sections = len(sections)
    cols = min(n_sections, 3)
    rows = (n_sections + cols - 1) // cols

    sec_w = 560
    sec_h = 180
    gap_x = 40
    gap_y = 30
    total_w = cols * sec_w + (cols - 1) * gap_x
    start_x = (W - total_w) // 2

    for idx, section in enumerate(sections):
        col = idx % cols
        row = idx // cols
        sx = start_x + col * (sec_w + gap_x)
        sy = cy + row * (sec_h + gap_y) + 20

        dh = _draw_text_line(
            draw, section["heading"],
            sx + 16, sy + 10,
            font_heading, (200, 180, 255),
            shadow_color=(0, 0, 0, 160),
        )

        item_y = sy + 10 + dh + 6
        for item in section["items"][:5]:
            bullet = f"\u2022 {item}"
            max_w = sec_w - 36
            item_h = _draw_text_line(
                draw, bullet,
                sx + 16, item_y,
                font_body, (210, 210, 225),
                shadow_color=(0, 0, 0, 120),
                max_w=max_w,
            )
            item_y += item_h

    return image


def generate_text_based_image(prompt: str, output_file: str) -> str:
    content = _generate_structured_content(prompt)
    if content is None:
        content = {
            "title": " ".join(prompt.strip().split()[:6]),
            "subtitle": "",
            "sections": [
                {"heading": "Overview", "items": ["Generated from your request"]},
            ],
        }

    template_prompt = _build_template_prompt(prompt)
    bg_bytes = _fetch_image_bytes(template_prompt)

    try:
        with Image.open(BytesIO(bg_bytes)) as bg:
            bg.load()
            if bg.width < 256 or bg.height < 256:
                raise RuntimeError("The background image was unexpectedly small.")
            canvas = bg.convert("RGBA")

        canvas = _draw_readable_text(canvas, content)

        destination = Path(output_file)
        destination.parent.mkdir(parents=True, exist_ok=True)
        canvas.convert("RGB").save(destination, "PNG", optimize=True)
    except UnidentifiedImageError as exc:
        raise RuntimeError("The image service did not return a valid picture.") from exc

    return str(output_file)


def generate_normal_image(prompt: str, output_file: str) -> str:
    intelligent_prompt = prompt
    try:
        resp = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={
                "model": "mistral:latest",
                "prompt": (
                    "You are an expert AI image prompt engineer.\n\n"
                    "Convert the user request into a clear, detailed image-generation prompt.\n\n"
                    "Rules:\n"
                    "- Understand the real meaning of the prompt.\n"
                    "- If user says Python, Java, React, PHP, etc., treat it as programming language.\n"
                    "- Do not create animals unless user clearly asks for animals.\n"
                    "- Add useful visual details.\n"
                    "- Return only the final image prompt.\n\n"
                    f"User request:\n{prompt.strip()}\n"
                ),
                "stream": False,
            },
            timeout=120,
        )
        resp.raise_for_status()
        intelligent_prompt = resp.json()["response"].strip()
        if not intelligent_prompt:
            intelligent_prompt = prompt
    except Exception:
        intelligent_prompt = prompt

    visual_prompt = _build_visual_prompt(intelligent_prompt)
    image_bytes = _fetch_image_bytes(visual_prompt)

    try:
        with Image.open(BytesIO(image_bytes)) as generated:
            generated.load()
            if generated.width < 256 or generated.height < 256:
                raise RuntimeError("The generated image was unexpectedly small.")
            image = generated.convert("RGB")
            destination = Path(output_file)
            destination.parent.mkdir(parents=True, exist_ok=True)
            image.save(destination, "PNG", optimize=True)
    except UnidentifiedImageError as exc:
        raise RuntimeError("The image service did not return a valid picture.") from exc

    return str(output_file)


def generate_image(prompt: str, output_file: str) -> str:
    if not prompt or not prompt.strip():
        raise ValueError("An image prompt is required.")

    if _needs_readable_text(prompt):
        try:
            return generate_text_based_image(prompt, output_file)
        except RuntimeError:
            pass

    return generate_normal_image(prompt, output_file)
