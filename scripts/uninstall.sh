#!/usr/bin/env bash
# Remove the HA Auto Manager custom integration without deleting data.
#
# The integration is moved to a timestamped backup directory; the backend
# database, exports, backups and documents are never touched.
set -euo pipefail

HA_CONFIG="${HA_CONFIG_DIR:-}"
ASSUME_YES=0
for arg in "$@"; do
  case "$arg" in
    -y|--yes) ASSUME_YES=1 ;;
    -h|--help)
      sed -n '2,8p' "$0"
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
  echo "Usage: $0 /path/to/homeassistant/config [--yes]" >&2
  exit 1
fi

TARGET="$HA_CONFIG/custom_components/auto_manager"
if [[ ! -d "$TARGET" ]]; then
  echo "Integration is not installed at: $TARGET"
  exit 0
fi

if [[ "$ASSUME_YES" -ne 1 ]]; then
  read -r -p "Move $TARGET to a backup folder and remove it from HA? [y/N] " answer
  case "$answer" in
    y|Y|yes|YES) ;;
    *) echo "Cancelled."; exit 0 ;;
  esac
fi

BACKUP="$HA_CONFIG/custom_components/auto_manager.removed.$(date +%Y%m%d_%H%M%S)"
mv "$TARGET" "$BACKUP"
echo "Integration moved to: $BACKUP"
echo "Restart Home Assistant to unload the integration."
echo "Backend data was not modified."
