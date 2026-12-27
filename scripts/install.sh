#!/usr/bin/env bash
# Install the HA Auto Manager custom integration into a Home Assistant config dir.
#
# Usage:
#   ./scripts/install.sh [HA_CONFIG_DIR] [--with-dashboard]
#
# Examples:
#   ./scripts/install.sh /config
#   HA_CONFIG_DIR=/config ./scripts/install.sh
#
# The script never edits configuration.yaml and never restarts Home Assistant.
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd -- "${SCRIPT_DIR}/.." && pwd)"

HA_CONFIG="${HA_CONFIG_DIR:-}"
WITH_DASHBOARD=0
for arg in "$@"; do
  case "$arg" in
    --with-dashboard) WITH_DASHBOARD=1 ;;
    -h|--help)
      sed -n '2,12p' "$0"
      exit 0
      ;;
    *)
      if [[ -z "$HA_CONFIG" ]]; then
        HA_CONFIG="$arg"
      else
        echo "Unknown argument: $arg" >&2
        exit 1
      fi
      ;;
  esac
done

if [[ -z "$HA_CONFIG" ]]; then
  echo "Home Assistant config directory is required." >&2
  echo "Usage: $0 /path/to/homeassistant/config [--with-dashboard]" >&2
  exit 1
fi

if [[ ! -d "$HA_CONFIG" ]]; then
  echo "Directory does not exist: $HA_CONFIG" >&2
  exit 1
fi

TARGET="$HA_CONFIG/custom_components/auto_manager"
mkdir -p "$HA_CONFIG/custom_components"

if [[ -e "$TARGET" ]]; then
  BACKUP="$HA_CONFIG/custom_components/auto_manager.backup.$(date +%Y%m%d_%H%M%S)"
  echo "Existing integration moved to: $BACKUP"
  mv "$TARGET" "$BACKUP"
fi

cp -a "$PROJECT_ROOT/custom_components/auto_manager" "$TARGET"
echo "Installed integration: $TARGET"

if [[ "$WITH_DASHBOARD" -eq 1 ]]; then
  WWW_DIR="$HA_CONFIG/www/auto-manager"
  mkdir -p "$WWW_DIR"
  cp -a "$PROJECT_ROOT/dashboard/." "$WWW_DIR/"
  echo "Copied dashboard files to: $WWW_DIR"
fi

cat <<'EOF'

Next steps:
  1. Restart Home Assistant (Developer Tools -> Restart, or your usual method).
  2. Settings -> Devices & services -> Add integration -> "HA Auto Manager".
  3. Enter the backend URL, for example http://homeassistant.local:8650.
  4. Paste the API key if AUTO_MANAGER_API_KEY is set on the backend.

The dashboard is not installed automatically in YAML mode. See docs/HOME_ASSISTANT.md.
EOF
