#!/usr/bin/env bash
set -e

# ==========================================
# Find system Python, then create/use venv
# ==========================================
PYTHON_CMD=""

check_python() {
  if command -v python3 &>/dev/null; then
    PYTHON_CMD="python3"
  elif command -v python &>/dev/null && python --version 2>&1 | grep -q "^Python 3"; then
    PYTHON_CMD="python"
  fi
}

check_python

if [ -z "$PYTHON_CMD" ]; then
  echo "Python 3 is required but not found."
  if command -v apt-get &>/dev/null; then
    sudo apt-get update -qq
    sudo apt-get install -y python3 python3-pip python3-venv
  elif command -v brew &>/dev/null; then
    brew install python
  else
    echo "Install Python 3 manually."
    exit 1
  fi
  check_python
fi

echo "System: $($PYTHON_CMD --version)"

# Ensure venv module is available
if ! $PYTHON_CMD -c "import venv" 2>/dev/null; then
  if command -v apt-get &>/dev/null; then
    sudo apt-get install -y python3-venv
  fi
fi

# Create venv if missing or wrong platform
VENV_DIR=".venv"
if [ -d "$VENV_DIR" ]; then
  if [ ! -f "$VENV_DIR/bin/python" ]; then
    echo "Removing incompatible venv (created by Windows)..."
    rm -rf "$VENV_DIR"
  fi
fi
if [ ! -d "$VENV_DIR" ]; then
  echo "Creating virtual environment..."
  $PYTHON_CMD -m venv "$VENV_DIR"
fi

# Use venv python from now on
PYTHON_CMD="$VENV_DIR/bin/python"
PIP_CMD="$VENV_DIR/bin/pip"

echo "Using: $($PYTHON_CMD --version)  ($VENV_DIR)"

# ==========================================
# Python Package Dependencies (skip if already installed)
# ==========================================
if ! $PYTHON_CMD -c "import jinja2" 2>/dev/null; then
  echo "Installing jinja2..."
  $PIP_CMD install -q jinja2
fi

# ==========================================
# PDF Engine(s)
# ==========================================
# playwright — primary (self-contained Chromium)
if ! $PYTHON_CMD -c "import playwright" 2>/dev/null; then
  echo "Installing playwright..."
  $PIP_CMD install -q playwright

  # Workaround for ubuntu26.04-x64 which is not yet in Playwright's manifest
  if grep -qi "ubuntu.*26\.04" /etc/os-release 2>/dev/null; then
    if [ -z "${PLAYWRIGHT_HOST_PLATFORM_OVERRIDE:-}" ]; then
      export PLAYWRIGHT_HOST_PLATFORM_OVERRIDE=ubuntu24.04-x64
    fi
    # t64 library packages required on 26.04
    if command -v apt-get &>/dev/null; then
      sudo apt-get install -y -qq \
        libnss3 libnspr4 \
        libatk1.0-0t64 libatk-bridge2.0-0t64 libatspi2.0-0t64 \
        libcups2t64 \
        libxkbcommon0 libxcomposite1 libxdamage1 libxfixes3 libxrandr2 \
        libgbm1 libdrm2 \
        libpango-1.0-0 libcairo2 \
        libasound2t64 libwayland-client0 2>/dev/null || true
    fi
  fi

  echo "Downloading Chromium..."
  $PYTHON_CMD -m playwright install chromium 2>/dev/null || true
fi

# weasyprint — optional, only when PDF_ENGINE=weasyprint
PDF_ENGINE="${PDF_ENGINE:-playwright}"
if [ "$PDF_ENGINE" = "weasyprint" ]; then
  if ! $PYTHON_CMD -c "import weasyprint" 2>/dev/null; then
    if command -v apt-get &>/dev/null; then
      echo "Installing weasyprint system dependencies (cairo, pango)..."
      sudo apt-get install -y libcairo2 libpango-1.0-0 libpangocairo-1.0-0 libffi-dev shared-mime-info
    fi
    if ! $PYTHON_CMD -c "import weasyprint" 2>/dev/null; then
      echo "Installing weasyprint via pip..."
      $PIP_CMD install -q weasyprint
    fi
  fi
fi

# ==========================================
# Platform workaround (run once)
# ==========================================
if grep -qi "ubuntu.*26\.04" /etc/os-release 2>/dev/null; then
  if [ -z "${PLAYWRIGHT_HOST_PLATFORM_OVERRIDE:-}" ]; then
    export PLAYWRIGHT_HOST_PLATFORM_OVERRIDE=ubuntu24.04-x64
    echo "[playwright] ubuntu26.04-x64 detected, overriding to ubuntu24.04-x64"
  fi
fi

# ==========================================
# Core Build Function
# ==========================================
build_resume() {
  local PROFILE=$1
  local LANG=$2
  local THEME=${3:-2026}
  local VISIBILITY=${4:-private}

  if [ ! -d "roles/${PROFILE}" ]; then
    echo "Error: profile '${PROFILE}' not found in roles/"
    return 1
  fi

  mkdir -p "dist"

  local GREEN='\033[32m' RESET='\033[0m' CHECK="✓"

  local BUILD_OUTPUT
  BUILD_OUTPUT=$($PYTHON_CMD scripts/build.py -p "${PROFILE}" -l "${LANG}" -t "${THEME}" -v "${VISIBILITY}" 2>&1)

  local HTML_STATUS="FAIL"
  local PDF_STATUS="SKIP"
  while IFS= read -r line; do
    case "$line" in
      "HTML|OK")   HTML_STATUS="OK"   ;;
      "PDF|OK")    PDF_STATUS="OK"    ;;
      "PDF|SKIP")  PDF_STATUS="SKIP"  ;;
      *)           [ -n "$line" ] && echo "$line" ;;
    esac
  done <<< "$BUILD_OUTPUT"

  local HTML_ICON="$HTML_STATUS"
  local PDF_ICON="$PDF_STATUS"
  [ "$HTML_STATUS" = "OK" ] && HTML_ICON="${GREEN}${CHECK}${RESET}"
  [ "$PDF_STATUS" = "OK" ] && PDF_ICON="${GREEN}${CHECK}${RESET}"

  echo -e "Profile: [${PROFILE}] | Lang: [${LANG}] | Theme: [${THEME}] | Visibility: [${VISIBILITY}] | HTML [${HTML_ICON}] | PDF [${PDF_ICON}]"
}

# ==========================================
# Execution Routing
# ==========================================
if [ "$#" -eq 0 ]; then
  echo "No parameters. Building all profiles + visibility levels..."
  LANGS=("en")
  VISIBILITY_LEVELS=("private" "public")
  for MODEL_PATH in roles/*/; do
    PROFILE=$(basename "${MODEL_PATH}")
    for LANG in "${LANGS[@]}"; do
      for VIS in "${VISIBILITY_LEVELS[@]}"; do
        build_resume "${PROFILE}" "${LANG}" "2026" "${VIS}"
      done
    done
  done

elif [ "$#" -ge 2 ]; then
  build_resume "$1" "$2" "${3:-2026}" "${4:-private}"

else
  echo "Usage:"
  echo "  ./bootstrap.sh                                              # Build ALL profiles + visibility levels"
  echo "  ./bootstrap.sh <profile> <lang> [theme] [visibility]       # Build specific"
  echo ""
  echo "  Examples:"
  echo "  ./bootstrap.sh lead-engineer en"
  echo "  ./bootstrap.sh lead-engineer en 2026 private"
  echo "  ./bootstrap.sh senior-engineer en 2026 public"
  exit 1
fi
