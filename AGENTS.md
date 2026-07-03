# Agents.md — CV Composer

## Project Overview

Markdown → HTML/PDF resume builder with multi-profile, multi-language, multi-visibility support. Content in `database/`, profiles in `roles/`, themes in `templates/`, build system in `scripts/`.

## Build Commands

```bash
./bootstrap.sh                          # Build all profiles (Linux/WSL)
bootstrap.bat                           # Build all profiles (Windows)
./bootstrap.sh lead-engineer en         # Single profile
./bootstrap.sh lead-engineer en 2026 public  # Full options
```

Python directly:
```bash
python scripts/build.py -p lead-engineer -l en -t 2026 -v private
```

## Code Style

- Python 3.10+, Jinja2, no frameworks beyond stdlib
- `scripts/build.py` is the only Python source — keep it self-contained
- Markdown files use `- ` bullet syntax, `**bold**`, `[text](url)` links
- File naming: `YYYY-MM_description.md` for database entries, `NN-section-name.md` for role sections
- Visibility tags: `{private}`, `{public}`, `{private}...{/private}`, `{public}...{/public}`
- Model filters: `{model="profile1,profile2"}` on `###` lines
- Language fencing: `:::: {lang="en"}` ... `::::`

## Architecture

- `database/` → pure content (work experience, education)
- `roles/` → profile definitions referencing database entries
- `templates/<theme>/main.html` → Jinja2 template with `@include` directives
- `scripts/build.py` → include resolver, markdown parser, Jinja2 renderer, PDF generator
- Bootstrap scripts handle venv, dependencies, orchestration

## Key Patterns

- One `Entry` object per `###` heading — role, company, location, date, context, bullets
- Skills grid triggers on `##` headings matching `/Tools|Technologies|Skills/i`
- Header wrapping: first `# h1` in `01-header.md` → `<header>` + `<div class="contact-info">`
- Circular include detection via absolute path `seen` set
- Platform-aware venv: Windows vs WSL detection + removal

## PDF Generation

- Primary: Playwright (Windows) / Fallback: WeasyPrint (Linux/WSL)
- Controlled by `PDF_ENGINE` env var
- `_UNSUPPORTED_PLATFORMS` set for Playwright platform override
