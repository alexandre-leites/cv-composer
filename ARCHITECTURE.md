# Architecture — Multi-Profile Resume Pipeline

This document describes the design, structural layout, and compilation mechanics of the automated, multi-profile, multi-language, multi-visibility resume system.

---

## 1. Architectural Philosophy

The core purpose of this design is to completely decouple **raw professional content** from **structural layouts**, **thematic styling**, and **output visibility** of resume variants.

```
+-------------------+       +---------------------+
|  database/        | ----> | roles/              |
|  (content layer)  |       | (presentation layer)|
+-------------------+       +---------------------+
                                     |
                                     v
+-------------------+       +---------------------+       +------------------+
|  templates/       | ----> |   build.py          | ----> | dist/            |
|  (presentation)   |       |   (compilation)     |       |  (html + pdf)    |
+-------------------+       |                     |       +------------------+
                            | 1. Include resolver |
                            | 2. Markdown parser  |
                            | 3. Attribute filter |
                            | 4. Jinja2 renderer  |
                            | 5. PDF generator    |
                            +---------------------+
```

### Key principles

**Single source of truth** — All work history, skills, and academic data points exist exactly once in `database/`. Profiles reference these records rather than duplicating them.

**Pure markdown storage** — Content contains zero raw HTML or presentation markup, enabling clean diffs, easy editing, and reuse across profiles.

**Declarative filtering** — Three independent attribute axes control inclusion:

| Axis | Attribute | Filter values |
|------|-----------|---------------|
| Profile | `{model="..."}` on `###` | `lead-engineer`, `senior-engineer` |
| Language | `{lang="..."}` on `::::` fences | `en`, `pt-br` |
| Visibility | `{private}` / `{public}` on any line | `private`, `public` |

---

## 2. Directory schema

```
/
├── .github/
│   └── workflows/
│       └── compile.yml.disabled          # CI/CD automation (disabled)
│
├── database/                             # Content layer (raw records)
│   ├── work/
│   │   └── experience/                   # Named: YYYY-MM_description.md
│   │       ├── 2024-06_example.md
│   │       └── ...
│   └── education/                        # Degree and certification records
│       ├── 2018-06_university.md
│       └── ...
│
├── roles/                                # Presentation layer (profile definitions)
│   ├── lead-engineer/                    # Management / leadership profile
│   │   ├── 00-title.md                   # HTML <title> content
│   │   ├── 01-header.md                  # Name + contact (supports {private}/{public})
│   │   ├── 02-tools-technologies-skills.md
│   │   ├── 03-recent-professional-experience.md
│   │   ├── 04-older-experience-summary.md
│   │   └── 05-educational-history.md
│   └── senior-engineer/                  # Individual contributor profile
│       ├── 00-title.md
│       └── ...
│
├── templates/                            # Presentation layer (themes)
│   └── 2026/
│       ├── main.html                     # Jinja2 template + inlined CSS
│       └── (supporting assets)
│
├── scripts/
│   └── build.py                          # Compiler (parser, renderer, PDF)
│
├── bootstrap.sh                          # Linux/WSL setup + build orchestrator
├── bootstrap.bat                         # Windows setup + build orchestrator
│
├── README.md                             # Usage documentation
└── ARCHITECTURE.md                       # This document
```

---

## 3. Pipeline execution lifecycle

### Stage 1: Bootstrap (bootstrap.sh / bootstrap.bat)

1. Detect system Python 3
2. Create or verify `.venv` — detects and removes venvs created by the other platform (Windows ↔ WSL)
3. Install `jinja2` via pip
4. Install PDF engine:
   - **Linux/WSL**: Install system libraries (`libcairo2`, `libpango-1.0-0`, `libpangocairo-1.0-0`, `libffi-dev`) via apt, then `weasyprint` via pip
   - **Windows**: Install `playwright` via pip, then download Chromium
5. Iterate over all profiles × visibility levels and call `build.py`

### Stage 2: Template loading (build.py)

```
build(profile, lang, theme, visibility)
    │
    ├── Read templates/<theme>/main.html
    ├── Read roles/<profile>/00-title.md → page_title
    ├── resolve_includes(main_html, profile, lang, visibility)
    │       │
    │       └── For each <!-- @include("path") -->:
    │               ├── Replace {{ profile }}, {{ lang }} in path
    │               ├── Detect circular includes (tracked via seen set)
    │               ├── If .md → parse_md(filepath, profile, lang, visibility)
    │               │               └── If 01-header.md → wrap_header(result)
    │               └── If other → read verbatim
    │
    ├── Jinja2.render(profile, lang, theme, visibility, page_title)
    │       │
    │       └── Variables available in template:
    │               {{ profile }} {{ lang }} {{ theme }}
    │               {{ visibility }} {{ profile_name }} {{ page_title }}
    │
    ├── Write HTML → dist/<theme>/resume-<profile>-<visibility>-<lang>.html
    └── Generate PDF → dist/<theme>/resume-<profile>-<visibility>-<lang>.pdf
            │
            ├── Try weasyprint → GTK/Pango (Linux/WSL)
            └── Fallback playwright → Chromium (Windows)
```

### Stage 3: Markdown parsing (parse_md)

The parser processes markdown line-by-line, maintaining state for:

- **Entry** — started by `###`, flushed by next `###` / `##` / blank
- **Fence** — tracking `:::: {lang="..."}` nesting depth
- **Skills mode** — activated by `## Tools, Technologies, and Skills`

Line type detection order:

```
 1. Fence opening   ::: {lang="..."}       → fence_stack push, skip if wrong lang
 2. Include ::: {include="..."}             → recursive parse_md call
 3. Fence closing   :::                     → fence_stack pop
 4. Skip wrong-lang content                 → early continue
 5. Empty line                              → early continue
 6. h1  # text                              → flush_entry, flush_skills, emit <h1>
 7. h2  ## text                             → flush_entry, emit <h2>, toggle skills mode
 8. Skills bullet  - text                   → collect into skills_bullets
 9. Entry role  ### Role {model="..."}      → new Entry, apply model + visibility filter
10. Company  #### Company — Location        → entry.company, entry.location
11. Date  > date                            → entry.date
12. Context  >> text                        → entry.context (accumulates)
13. Bullet  - text / * text                → entry.bullets.append()
14. Plain text                              → entry.context or standalone <p>
```

### Stage 4: Entry rendering (render_entry)

Renders an `Entry` object into an HTML fragment:

```html
<div class="entry">
  <div class="entry-header">
    <span class="entry-title">
      <span class="role">Senior Engineer</span>
      <span class="normal-text">•</span>
      <span class="company">Company Name</span>
    </span>
    <span class="entry-date">Jan 2020 — Present</span>
  </div>
  <div class="entry-context">Brief context</div>
  <ul class="entry-bullets">
    <li>Bullet one</li>
    <li>Bullet two</li>
  </ul>
</div>
```

Work entries render as `role • company`, education entries as `institution degree`.

### Stage 5: Header wrapping (wrap_header)

The first `# Name` heading in `01-header.md` is detected and wrapped in `<header>` with subsequent text placed in `<div class="contact-info">`:

```html
<header>
  <h1>John Doe</h1>
  <div class="contact-info">
    Berlin, Germany • <a href="...">linkedin</a><br>
    email@example.com
  </div>
</header>
```

---

## 4. Attribute filtering system

### Model filtering

The `{model="a,b,c"}` attribute on `###` headings controls which profiles include an entry:

```python
models = [m.strip() for m in model_m.group(1).split(",")]
if profile not in models:
    skip_entry = True
```

Multiple values use `match_any` semantics (comma-separated). Entries without the attribute are included in all profiles. The attribute tag is stripped from the final output.

### Language fencing

The `{lang="..."}` attribute on `::::` fences controls language inclusion. If the fenced language differs from the target, content inside the fence is skipped. Fences can be nested (`::::` outer, `::` inner) with depth tracking via a stack.

### Visibility filtering

`{private}` and `{public}` tags work at three levels:

| Level | Detection | Public | Private |
|-------|-----------|--------|---------|
| **Entry** | `{private}` / `{public}` on `###` line | Skip if `{private}` | Skip if `{public}` |
| **Line** | `{private}` / `{public}` on `####`, `>`, `>>`, `-`, `*`, text | Skip if `{private}` | Skip if `{public}` |
| **Inline** | `{private}...{/private}` / `{public}...{/public}` within a line | Strip tagged portion | Strip tagged portion |

Key implementation details:

```python
def strip_visibility_tags(text: str, visibility: str) -> str:
    if visibility == "public":
        text = PRIVATE_INLINE_RE.sub("", text)       # remove private content
        text = PUBLIC_INLINE_RE.sub(r"\1", text)      # keep public content, strip tags
    else:
        text = PRIVATE_INLINE_RE.sub(r"\1", text)     # keep private content, strip tags
        text = PUBLIC_INLINE_RE.sub("", text)          # remove public content
    text = PRIVATE_ATTR_RE.sub("", text)               # strip standalone {private}
    text = PUBLIC_ATTR_RE.sub("", text)                # strip standalone {public}
    return text.strip()

def is_line_hidden(text: str, visibility: str) -> bool:
    without_inline = PRIVATE_INLINE_RE.sub("", text)
    without_inline = PUBLIC_INLINE_RE.sub("", without_inline)
    if visibility == "public" and PRIVATE_ATTR_RE.search(without_inline):
        return True
    if visibility == "private" and PUBLIC_ATTR_RE.search(without_inline):
        return True
    return False
```

The `is_line_hidden` check removes inline pairs first, then checks for standalone `{private}` / `{public}`. This prevents false positives when only an inline tag is present.

---

## 5. Include resolution

The `<!-- @include("path") -->` directive provides template composition:

```python
INCLUDE_RE = re.compile(r'<!--\s*@include\("([^"]+)"\)\s*-->')
```

Resolution logic:
1. Replace `{{ profile }}` and `{{ lang }}` placeholders in the path
2. Resolve relative to project root (`BASE`)
3. Detect and reject circular includes (tracked via a `seen` set of absolute paths)
4. `.md` files → `parse_md(filepath, profile, lang, visibility)`
5. `01-header.md` → additionally passes through `wrap_header()`
6. Other files → read verbatim as raw text

---

## 6. PDF generation

Two strategies, tried in order:

| Strategy | Platform | Method |
|----------|----------|--------|
| **WeasyPrint** | Linux/WSL | `HTML(string=final).write_pdf(path)` — uses system Pango/Cairo |
| **Playwright** | Windows | `chromium.launch()` → `page.goto(html_path)` → `page.pdf()` — self-contained Chromium |

Both are wrapped in `try/except`. If neither is available, PDF generation is skipped with a warning.

---

## 7. Skills grid rendering

When the parser encounters `## Tools, Technologies, and Skills` (or similar heading matching `SKILLS_HEADING_RE`), subsequent `- bullet` lines are collected into a list. On heading change, bullets are distributed into a 3-column CSS grid:

```python
col_size = max(1, (len(skills_bullets) + 2) // 3)
cols = [skills_bullets[i:i + col_size]
        for i in range(0, len(skills_bullets), col_size)]
```

Output HTML:

```html
<div class="skills-container">
  <ul class="skills-list"><li>Skill A1</li><li>Skill A2</li></ul>
  <ul class="skills-list"><li>Skill B1</li><li>Skill B2</li></ul>
  <ul class="skills-list"><li>Skill C1</li><li>Skill C2</li></ul>
</div>
```

---

## 8. Output structure

```
dist/<theme>/
├── resume-<profile>-<visibility>-<lang>.html
└── resume-<profile>-<visibility>-<lang>.pdf
```

When running `bootstrap.sh` / `bootstrap.bat` with no arguments, all combinations are built:

- `lead-engineer` × `private` × `en`
- `lead-engineer` × `public` × `en`
- `senior-engineer` × `private` × `en`
- `senior-engineer` × `public` × `en`

---

## 9. Cross-platform venv handling

The `.venv` directory is created by the platform that ran bootstrap first. The other platform detects and removes it before recreating:

```bash
# bootstrap.sh (Linux/WSL)
if [ -f "$VENV_DIR/bin/python" ]; then
    :  # Linux venv — ok
else
    rm -rf "$VENV_DIR"  # Windows venv — remove
fi
```

```batch
:: bootstrap.bat (Windows)
if not exist ".venv\Scripts\python.exe" (
    if exist ".venv" rmdir /s /q .venv  REM Linux venv — remove
    python -m venv .venv
)
```

---

## 10. CI/CD (GitHub Actions)

The workflow file is currently disabled (`compile.yml.disabled`). When enabled, it:

1. Runs on pushes to `database/`, `roles/`, `scripts/`, or `templates/`
2. Installs Python + system dependencies on `ubuntu-latest`
3. Executes `bootstrap.sh` which builds all profiles × visibility levels
4. Uploads `dist/**/*.{html,pdf}` as build artifacts
