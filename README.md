# CV Composer — Multi-Profile Resume Builder

Turn markdown entries into styled HTML + PDF resumes with support for multiple profiles, languages, visibility levels, and themes.

---

## Quickstart

### Linux / WSL

```bash
./bootstrap.sh                                         # Build ALL profiles + visibility levels
./bootstrap.sh lead-engineer en                        # Single profile, default theme
./bootstrap.sh lead-engineer en 2026                   # Explicit theme
./bootstrap.sh lead-engineer en 2026 public            # Explicit theme + visibility
```

### Windows

```batch
bootstrap.bat                                          # Build ALL profiles + visibility levels
bootstrap.bat lead-engineer en                         # Single profile, default theme
bootstrap.bat lead-engineer en 2026                    # Explicit theme
bootstrap.bat lead-engineer en 2026 public             # Explicit theme + visibility
```

### Output

```
dist/<theme>/resume-<profile>-<visibility>-<lang>.html
dist/<theme>/resume-<profile>-<visibility>-<lang>.pdf
```

Example: `dist/2026/resume-lead-engineer-private-en.html`

---

## Getting Started

1. **Fork or clone** this repo.
2. **Edit `roles/<profile>/01-header.md`** — replace name, location, and contact info.
3. **Populate `database/work/experience/`** — add your work history as markdown files.
4. **Populate `database/education/`** — add your education entries.
5. **Run `./bootstrap.sh`** (Linux/WSL) or `bootstrap.bat` (Windows).

---

## Profiles

Each `roles/<profile>/` folder contains markdown section files that reference entries from `database/`. Create a new profile by copying an existing folder and adjusting the content.

```
roles/
├── lead-engineer/                     # Management / leadership profile
│   ├── 00-title.md                    # HTML <title> content
│   ├── 01-header.md                   # Name, title, contact info
│   ├── 02-tools-technologies-skills.md
│   ├── 03-recent-professional-experience.md
│   ├── 04-older-experience-summary.md
│   └── 05-educational-history.md
└── senior-engineer/                   # Individual contributor profile
    ├── 00-title.md
    ├── 01-header.md
    └── ...
```

### Section file numbering

| File | Purpose |
|------|---------|
| `00-title.md` | Plain text used as the HTML `<title>` (e.g. `John Doe — Lead Engineer`) |
| `01-header.md` | `# Name` followed by contact lines. Detected and wrapped in `<header>` with `.contact-info` |
| `02-tools-technologies-skills.md` | `## Tools, Technologies, and Skills` heading triggers 3-column grid rendering |
| `03-*` through `05-*` | Work history, summaries, education sections with `##` headings |

---

## Database

All factual data lives in `database/` as markdown files. Entries can be shared across profiles via model filtering.

```
database/
├── work/
│   └── experience/                   # Named chronologically: YYYY-MM_description.md
│       ├── 2024-06_example.md
│       └── ...
└── education/                        # Degree and certification records
    ├── 2018-06_university.md
    └── ...
```

### Entry format

```markdown
### Senior Engineer {model="lead-engineer,senior-engineer"}
#### Company Name — Location
> Jan 2020 — Present

>> Brief context line (optional)

- Bullet point with **bold** and [links](https://example.com)
- Another bullet
```

### Entry format reference

| Syntax | Meaning |
|--------|---------|
| `### Role {model="a,b"}` | Role heading with comma-separated profile filter |
| `#### Company — Location` | Company name, optionally with location (em-dash or en-dash) |
| `> date` | Date range (rendered in Cambria) |
| `>> context` | Brief context paragraph (accumulates across lines) |
| `-` / `*` bullet | Professional achievement with richtext support |
| `**bold**` | Rendered as `<strong>` |
| `[text](url)` | Rendered as `<a href="url">` |
| `\` at end of line | Line break (`<br>`) |

### Education entries

```markdown
### MBA, Business Intelligence {model="lead-engineer"}
#### MIT
> Mar 2018 — Aug 2020
```

Education entries omit `model` or use it for filtering. The `###` text becomes the degree name (rendered in normal weight) and `####` becomes the institution (rendered in bold/Cambria).

---

## Visibility: Private vs Public

Build two variants of each resume by tagging sensitive content with `{private}` or `{public}`.

| Tag | Private build | Public build |
|-----|:---:|:---:|
| *(no tag)* | Shown | Shown |
| `{private}` | Shown (tag stripped) | Hidden |
| `{public}` | Hidden | Shown (tag stripped) |

### Tag placement

| Scope | Example | Effect |
|-------|---------|--------|
| **Entry** | `### Role {private}` | Entire work or education entry hidden |
| **Line** | `- confidential detail {private}` | Single line hidden |
| **Inline** | `phone {private}+49 123{/private} email` | Tagged portion stripped, rest kept |

### Real-world example

In `01-header.md`:

```markdown
# John Doe

Berlin, Germany • [https://linkedin.com/in/john-doe](https://linkedin.com/in/john-doe)\
john.doe@outlook.com • +49 123456789 {private}
contact@johndoe.com {public}
```

| Build | Contact shown |
|-------|---------------|
| `private` | `john.doe@outlook.com • +49 123456789` |
| `public` | `contact@johndoe.com` |

---

## Model filtering

Tag entries with `{model="profile1,profile2"}` on the `###` line to control which profiles include them. Comma-separated values use `match_any` semantics — if the current profile matches any listed value, the entry is included. Entries without the attribute are included in all profiles.

```markdown
### Lead Engineer {model="lead-engineer"}
### Senior Engineer {model="lead-engineer,senior-engineer"}
### Freelance Consultant              ← included in all profiles
```

---

## Language fencing

Content inside `::::` blocks is included only when the target language matches:

```markdown
:::: {lang="en"}
- Developed features in **Python**
::::

:::: {lang="pt-br"}
- Desenvolvi funcionalidades em **Python**
::::
```

Build with `python scripts/build.py -l pt-br` to produce a Portuguese variant.

---

## Themes

Themes live in `templates/<theme>/main.html` — a Jinja2 template with inlined CSS. Create new themes by copying an existing one and adjusting the CSS and layout.

### Template variables

| Variable | Description |
|----------|-------------|
| `{{ profile }}` | Profile name (e.g. `lead-engineer`) |
| `{{ lang }}` | Language code (e.g. `en`) |
| `{{ theme }}` | Theme name |
| `{{ visibility }}` | Visibility level (`private` or `public`) |
| `{{ profile_name }}` | Human-readable profile name |
| `{{ page_title }}` | Content of `00-title.md` |

### @include directives

Templates use HTML comments to pull in section files:

```html
<!-- @include("roles/{{ profile }}/01-header.md") -->
```

The include resolver replaces `{{ profile }}` and `{{ lang }}` with current values before reading the file.

---

## Build system

```
bootstrap.sh / .bat
    │
    ├── 1. Find system Python
    ├── 2. Create/verify .venv
    ├── 3. Install jinja2 (+ weasyprint on Linux, playwright on Windows)
    └── 4. Run build.py for each profile × visibility

scripts/build.py
    │
    ├── 1. Read theme template (main.html)
    ├── 2. Resolve @include directives → parse markdown
    ├── 3. Filter by model, lang, visibility
    ├── 4. Render Jinja2 template → HTML
    └── 5. Generate PDF (weasyprint → playwright fallback)
```

### CLI reference

```
python scripts/build.py [-p PROFILE] [-l LANG] [-t THEME] [-v VISIBILITY]

  -p, --profile       Profile name (default: lead-engineer)
  -l, --lang          Language code (default: en)
  -t, --theme         Theme folder (default: 2026)
  -v, --visibility    Visibility: private | public (default: private)
```

---

## Dependencies

| Package | Platform | Install method |
|---------|----------|---------------|
| Python 3.10+ | All | System package manager or python.org |
| Jinja2 | All | `pip install jinja2` |
| WeasyPrint | Linux/WSL | `apt install libcairo2 libpango-1.0-0 libpangocairo-1.0-0 libffi-dev` + `pip install weasyprint` |
| Playwright | Windows | `pip install playwright` + `python -m playwright install chromium` |

`bootstrap.sh` / `bootstrap.bat` handle all setup automatically on first run.

---

## Windows vs WSL

| Step | Linux/WSL | Windows |
|------|-----------|---------|
| Bootstrap | `./bootstrap.sh` | `bootstrap.bat` |
| Venv path | `.venv/bin/python` | `.venv\Scripts\python.exe` |
| PDF engine | WeasyPrint (native Pango) | Playwright (Chromium) |
| Fonts | Calibri + Cambria via MS fonts | System-installed Calibri + Cambria |

---

## Customization Checklist

- [ ] Update `roles/*/01-header.md` with your name, location, and contact info
- [ ] Add your work history to `database/work/experience/` (see existing files for format)
- [ ] Add your education entries to `database/education/`
- [ ] Update `roles/*/02-tools-technologies-skills.md` with your skills
- [ ] Adjust `roles/*/00-title.md` for each profile
- [ ] Create additional profiles under `roles/` as needed
- [ ] Design custom themes under `templates/`
- [ ] Enable CI/CD by renaming `.github/workflows/compile.yml.disabled` → `compile.yml`
