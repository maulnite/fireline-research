#!/usr/bin/env bash
# Install only into project-owned storage. Never activate or mutate shared envs.
set -euo pipefail
cd "$(dirname "$0")/.."
R0B_LOCAL_ROOT="$PWD/.local/r0b"
mkdir -p "$R0B_LOCAL_ROOT/logs"
export UV_CACHE_DIR="$R0B_LOCAL_ROOT/uv-cache"
export UV_PYTHON_INSTALL_DIR="$R0B_LOCAL_ROOT/python"
command -v uv >/dev/null
uv python install 3.12.12 --no-bin --install-dir "$UV_PYTHON_INSTALL_DIR" \
  > "$R0B_LOCAL_ROOT/logs/python_install.log" 2>&1
if [[ ! -f "$R0B_LOCAL_ROOT/venv/pyvenv.cfg" ]]; then
  uv venv --python 3.12.12 --no-project "$R0B_LOCAL_ROOT/venv" \
    > "$R0B_LOCAL_ROOT/logs/venv_create.log" 2>&1
fi
if ! rg -q '^include-system-site-packages = false$' "$R0B_LOCAL_ROOT/venv/pyvenv.cfg"; then
  printf '%s\n' 'Refusing environment with shared site packages' >&2
  exit 1
fi
uv pip sync --python "$R0B_LOCAL_ROOT/venv/bin/python" --require-hashes \
  configs/r0b/requirements.lock > "$R0B_LOCAL_ROOT/logs/dependency_install.log" 2>&1
uv pip check --python "$R0B_LOCAL_ROOT/venv/bin/python" \
  > "$R0B_LOCAL_ROOT/logs/dependency_check.log" 2>&1
"$R0B_LOCAL_ROOT/venv/bin/python" -c \
  'import sys; assert sys.version_info[:3] == (3, 12, 12); print(sys.version)'
