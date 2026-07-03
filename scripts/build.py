#!/usr/bin/env python3
import re
import os
import sys
import argparse
from pathlib import Path
from typing import Optional
from jinja2 import Environment, FileSystemLoader

BASE = Path(__file__).resolve().parent.parent
DIST = BASE / "dist"

_UNSUPPORTED_PLATFORMS = {"ubuntu26.04-x64"}


_OVERRIDE_WAS_PRINTED = False


def _ensure_playwright_platform():
    """Override Playwright's host platform detection on unsupported distros."""
    global _OVERRIDE_WAS_PRINTED
    if os.environ.get("PLAYWRIGHT_HOST_PLATFORM_OVERRIDE"):
        return
    try:
        if not os.path.exists("/etc/os-release"):
            return
        with open("/etc/os-release") as f:
            data = dict(line.strip().split("=", 1) for line in f if "=" in line)
        os_id = data.get("ID", "").strip('"')
        ver = data.get("VERSION_ID", "").strip('"')
        key = f"{os_id}{ver}-x64"
        if key in _UNSUPPORTED_PLATFORMS:
            os.environ["PLAYWRIGHT_HOST_PLATFORM_OVERRIDE"] = "ubuntu24.04-x64"
            if not _OVERRIDE_WAS_PRINTED:
                print(
                    f"[playwright] {key} not supported, overriding to ubuntu24.04-x64"
                )
                _OVERRIDE_WAS_PRINTED = True
    except Exception:
        pass


RICH_TEXT_RE = re.compile(r"\*\*(.+?)\*\*")
MD_LINK_RE = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
INCLUDE_RE = re.compile(r'<!--\s*@include\("([^"]+)"\)\s*-->')
HEADER_MODEL_RE = re.compile(r'model="([^"]+)"')
MODEL_ATTR_RE = re.compile(r'\s*\{model="[^"]+"\}')
SKILLS_HEADING_RE = re.compile(r"^##\s+.*(?:Tools|Technologies|Skills)", re.IGNORECASE)
PRIVATE_ATTR_RE = re.compile(r"\s*\{private\}")
PRIVATE_INLINE_RE = re.compile(r"\{private\}(.*?)\{/private\}")
PUBLIC_ATTR_RE = re.compile(r"\s*\{public\}")
PUBLIC_INLINE_RE = re.compile(r"\{public\}(.*?)\{/public\}")


def richtext(text: str) -> str:
    text = MD_LINK_RE.sub(r'<a href="\2">\1</a>', text)
    text = RICH_TEXT_RE.sub(r"<strong>\1</strong>", text)
    return text


def strip_visibility_tags(text: str, visibility: str) -> str:
    if visibility == "public":
        text = PRIVATE_INLINE_RE.sub("", text)
        text = PUBLIC_INLINE_RE.sub(r"\1", text)
    else:
        text = PRIVATE_INLINE_RE.sub(r"\1", text)
        text = PUBLIC_INLINE_RE.sub("", text)
    text = PRIVATE_ATTR_RE.sub("", text)
    text = PUBLIC_ATTR_RE.sub("", text)
    return text.strip()


def is_line_hidden(text: str, visibility: str) -> bool:
    without_inline = PRIVATE_INLINE_RE.sub("", text)
    without_inline = PUBLIC_INLINE_RE.sub("", without_inline)
    if visibility == "public" and PRIVATE_ATTR_RE.search(without_inline):
        return True
    if visibility == "private" and PUBLIC_ATTR_RE.search(without_inline):
        return True
    return False


class Entry:
    def __init__(self):
        self.role: Optional[str] = None
        self.company: Optional[str] = None
        self.location: Optional[str] = None
        self.date: Optional[str] = None
        self.context: Optional[str] = None
        self.bullets: Optional[list[str]] = None
        self.model_filter: Optional[str] = None

    def flush_context(self):
        if self.context:
            self.context = self.context.strip()


def render_entry(entry: Optional[Entry], visibility: str) -> str:
    if entry is None:
        return ""
    if entry.model_filter and not entry.role:
        return ""

    role = strip_visibility_tags(entry.role or "", visibility)
    company = strip_visibility_tags(entry.company or "", visibility)
    is_education = entry.model_filter is None

    parts = ['<div class="entry">']
    parts.append('<div class="entry-header">')
    parts.append('<span class="entry-title">')

    if not is_education:
        if role:
            parts.append(f'<span class="role">{role}</span>')
            parts.append(' <span class="normal-text">•</span> ')
        if company:
            parts.append(f'<span class="company">{company}</span>')
    else:
        if company:
            parts.append(f'<span class="company">{company}</span>')
        if role:
            parts.append(f' <span class="normal-text">{role}</span>')

    parts.append("</span>")

    if entry.date:
        date = strip_visibility_tags(entry.date, visibility)
        parts.append(f'<span class="entry-date">{date}</span>')

    parts.append("</div>")

    if entry.context:
        ctx = strip_visibility_tags(entry.context.strip(), visibility)
        ctx = richtext(ctx)
        parts.append(f'<div class="entry-context">{ctx}</div>')

    if entry.bullets:
        parts.append('<ul class="entry-bullets">')
        for b in entry.bullets:
            bullet = strip_visibility_tags(b, visibility)
            bullet = richtext(bullet)
            parts.append(f"<li>{bullet}</li>")
        parts.append("</ul>")

    parts.append("</div>")
    return "\n".join(parts)


def parse_md(filepath: str, profile: str, lang: str, visibility: str) -> str:
    content = Path(filepath).read_text(encoding="utf-8")
    lines = content.split("\n")
    out: list[str] = []
    entry: Optional[Entry] = None
    skip_entry = False
    skills_bullets: Optional[list[str]] = None

    fence_stack: list[int] = []
    fence_skip = False

    def flush_entry():
        nonlocal entry, skip_entry
        if entry is not None and not skip_entry:
            entry.flush_context()
            rendered = render_entry(entry, visibility)
            if rendered:
                out.append(rendered)
        entry = None
        skip_entry = False

    def flush_skills():
        nonlocal skills_bullets
        if skills_bullets:
            col_size = max(1, (len(skills_bullets) + 2) // 3)
            cols = [
                skills_bullets[i : i + col_size]
                for i in range(0, len(skills_bullets), col_size)
            ]
            out.append('<div class="skills-container">')
            for col in cols:
                out.append('<ul class="skills-list">')
                for item in col:
                    out.append(f"<li>{item}</li>")
                out.append("</ul>")
            out.append("</div>")
            skills_bullets = None

    i = 0
    while i < len(lines):
        raw = lines[i]
        stripped = raw.strip()

        # ---- fence opening (:::) ----
        m_fence_open = re.match(r"^(::+)\s*\{", stripped)
        if m_fence_open:
            depth = len(m_fence_open.group(1))
            # Check if it's an include directive - handle separately
            if re.match(r'^:::\s*\{include="', stripped):
                pass  # handled below
            else:
                attrs = stripped[depth:].strip().lstrip("{").rstrip("}")
                fenced_lang = re.search(r'lang="([^"]*)"', attrs)
                if fenced_lang and fenced_lang.group(1) != lang:
                    fence_skip = True
                fence_stack.append(depth)
                i += 1
                continue

        # ---- include directive ----
        m_inc = re.match(r'^:::\s*\{include="([^"]+)"\}', stripped)
        if m_inc:
            flush_entry()
            flush_skills()
            inc_path = Path(m_inc.group(1))
            if not inc_path.is_absolute():
                inc_path = BASE / inc_path
            out.append(parse_md(str(inc_path), profile, lang, visibility))
            i += 1
            continue

        # ---- fence closing ----
        m_fence_close = re.match(r"^(::+)$", stripped)
        if m_fence_close:
            depth = len(m_fence_close.group(1))
            if fence_stack and depth == fence_stack[-1]:
                fence_stack.pop()
                fence_skip = False
            i += 1
            continue

        # ---- skip content inside wrong-lang fence ----
        if fence_skip:
            i += 1
            continue

        # ---- empty line ----
        if not stripped:
            i += 1
            continue

        # ---- # h1 ----
        if re.match(r"^#\s", stripped) and not stripped.startswith("## "):
            flush_entry()
            flush_skills()
            out.append(f"<h1>{strip_visibility_tags(stripped[2:], visibility)}</h1>")
            i += 1
            continue

        # ---- ## h2 ----
        if stripped.startswith("## "):
            flush_entry()
            flush_skills()
            text = strip_visibility_tags(stripped[3:], visibility)
            out.append(f"<h2>{text}</h2>")
            if SKILLS_HEADING_RE.match(stripped):
                skills_bullets = []
            else:
                skills_bullets = None
            i += 1
            continue

        # ---- skills section bullets ----
        if skills_bullets is not None and stripped.startswith("- "):
            if is_line_hidden(stripped, visibility):
                i += 1
                continue
            skills_bullets.append(strip_visibility_tags(stripped[2:], visibility))
            i += 1
            continue

        if skills_bullets is not None and not stripped.startswith("- "):
            flush_skills()

        # ---- ### entry role ----
        if stripped.startswith("### "):
            flush_entry()
            text = stripped[4:]
            if is_line_hidden(text, visibility):
                skip_entry = True
                i += 1
                continue
            model_m = HEADER_MODEL_RE.search(text)
            if model_m:
                models = [m.strip() for m in model_m.group(1).split(",")]
                if profile not in models:
                    skip_entry = True
                    i += 1
                    continue
                entry = Entry()
                entry.role = MODEL_ATTR_RE.sub("", text).strip()
                entry.model_filter = model_m.group(1)
            else:
                entry = Entry()
                entry.role = text
            i += 1
            continue

        # ---- skip lines of filtered entry ----
        if skip_entry:
            i += 1
            continue

        # ---- #### company ----
        if stripped.startswith("#### "):
            if is_line_hidden(stripped, visibility):
                i += 1
                continue
            if entry is None:
                entry = Entry()
            text = stripped[5:]
            if " \u2014 " in text:
                parts = text.split(" \u2014 ", 1)
                entry.company = parts[0].strip()
                entry.location = parts[1].strip()
            elif " \u2013 " in text:
                parts = text.split(" \u2013 ", 1)
                entry.company = parts[0].strip()
                entry.location = parts[1].strip()
            else:
                entry.company = text
            i += 1
            continue

        # ---- > date ----
        if stripped.startswith("> ") and not stripped.startswith(">> "):
            if is_line_hidden(stripped, visibility):
                i += 1
                continue
            if entry is None:
                entry = Entry()
            entry.date = stripped[2:].strip()
            i += 1
            continue

        # ---- >> context ----
        if stripped.startswith(">> "):
            if is_line_hidden(stripped, visibility):
                i += 1
                continue
            if entry is None:
                entry = Entry()
            entry.context = (entry.context or "") + stripped[3:].strip() + " "
            i += 1
            continue

        # ---- * or - bullet (entry mode) ----
        if stripped.startswith("- ") or stripped.startswith("* "):
            if is_line_hidden(stripped, visibility):
                i += 1
                continue
            if entry is None:
                entry = Entry()
            bullet = stripped[2:]
            if entry.bullets is None:
                entry.bullets = []
            entry.bullets.append(bullet)
            i += 1
            continue

        # ---- plain text ----
        if stripped and not stripped.startswith("#"):
            if is_line_hidden(stripped, visibility):
                i += 1
                continue
            if entry is not None:
                entry.context = (entry.context or "") + stripped + " "
            else:
                text = richtext(strip_visibility_tags(stripped, visibility))
                text = re.sub(r" ?\\$", "<br>", text)
                out.append(f"<p>{text}</p>")
            i += 1
            continue

        i += 1

    flush_entry()
    flush_skills()
    return "\n".join(out)


def resolve_includes(text: str, profile: str, lang: str, visibility: str) -> str:
    seen: set[str] = set()

    def _resolve(match):
        path = match.group(1)
        path = path.replace("{{ profile }}", profile).replace("{{ lang }}", lang)

        full_path = Path(path)
        if not full_path.is_absolute():
            full_path = BASE / path

        abs_str = str(full_path.resolve())
        if abs_str in seen:
            return f"<!-- circular: {path} -->"
        seen.add(abs_str)

        if not full_path.exists():
            return f"<!-- missing: {path} -->"

        if path.endswith(".md"):
            result = parse_md(str(full_path), profile, lang, visibility)
            if "01-header.md" in path:
                result = wrap_header(result)
        else:
            result = full_path.read_text(encoding="utf-8")

        seen.discard(abs_str)
        return result

    return INCLUDE_RE.sub(_resolve, text)


def wrap_header(html: str) -> str:
    m = re.match(r"^(<h1>.*?</h1>)\s*(.*)", html, re.DOTALL)
    if not m:
        return html
    h1 = m.group(1)
    rest = m.group(2).strip()
    parts = ["<header>"]
    parts.append(f"    {h1}")
    if rest:
        rest = re.sub(r"<p>(.*?)</p>", r"\1", rest)
        rest = rest.replace("<br>", "<br>\n        ")
        parts.append('    <div class="contact-info">')
        parts.append(f"        {rest}")
        parts.append("    </div>")
    parts.append("</header>")
    return "\n".join(parts)


def build(profile: str, lang: str, theme: str, visibility: str = "private"):
    theme_dir = BASE / "templates" / theme
    main_path = theme_dir / "main.html"

    if not main_path.exists():
        print(f"Error: {main_path} not found")
        sys.exit(1)

    main_html = main_path.read_text(encoding="utf-8")

    title_file = BASE / "roles" / profile / "00-title.md"
    page_title = (
        title_file.read_text(encoding="utf-8").strip()
        if title_file.exists()
        else f"{profile.replace('-', ' ').title()} Resume"
    )

    resolved = resolve_includes(main_html, profile, lang, visibility)

    env = Environment(loader=FileSystemLoader(str(theme_dir)), autoescape=False)
    template = env.from_string(resolved)

    profile_name = profile.replace("-", " ").title()

    final = template.render(
        profile=profile,
        lang=lang,
        theme=theme,
        profile_name=profile_name,
        page_title=page_title,
        visibility=visibility,
    )

    DIST.mkdir(exist_ok=True)
    html_name = f"{theme}/resume-{profile}-{visibility}-{lang}.html"
    html_path = DIST / html_name
    html_path.parent.mkdir(parents=True, exist_ok=True)
    html_path.write_text(final, encoding="utf-8")
    print("HTML|OK")

    pdf_name = f"{theme}/resume-{profile}-{visibility}-{lang}.pdf"
    pdf_path = DIST / pdf_name
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_ok = False

    preferred = os.environ.get("PDF_ENGINE", "playwright").strip().lower()

    engines = []
    if preferred == "weasyprint":
        engines = ["weasyprint", "playwright"]
    else:
        engines = ["playwright", "weasyprint"]

    for engine in engines:
        if pdf_ok:
            break
        try:
            if engine == "playwright":
                _ensure_playwright_platform()
                from playwright.sync_api import sync_playwright

                with sync_playwright() as p:
                    browser = p.chromium.launch()
                    page = browser.new_page()
                    page.goto(html_path.as_uri(), wait_until="networkidle")
                    page.pdf(path=str(pdf_path), format="A4", print_background=True)
                    browser.close()
                pdf_ok = True
            elif engine == "weasyprint":
                from weasyprint import HTML as WP

                WP(string=final, base_url=str(html_path.parent)).write_pdf(pdf_path)
                pdf_ok = True
        except Exception:
            pass

    if pdf_ok:
        print("PDF|OK")
    else:
        print("PDF|SKIP")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build resume from markdown")
    parser.add_argument("--profile", "-p", default="lead-engineer")
    parser.add_argument("--lang", "-l", default="en")
    parser.add_argument("--theme", "-t", default="2026")
    parser.add_argument(
        "--visibility", "-v", default="private", choices=["private", "public"]
    )
    args = parser.parse_args()
    build(args.profile, args.lang, args.theme, args.visibility)
