#!/usr/bin/env bash
# Download the newest raw data release from GitHub and unpack it into data/raw/.
#
# Usage:
#   bash scripts/fetch_data_release.sh              # newest data-* release
#   bash scripts/fetch_data_release.sh data-2026-12-01   # a specific one
#
# Requires the GitHub CLI (gh), logged in with `gh auth login`.

set -euo pipefail

cd "$(dirname "$0")/.."

tag="${1:-}"
if [[ -z "$tag" ]]; then
  tag=$(gh release list --limit 100 --json tagName --jq '[.[] | select(.tagName | startswith("data-"))][0].tagName')
fi
if [[ -z "$tag" || "$tag" == "null" ]]; then
  echo "No data-* release found." >&2
  exit 1
fi

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

echo "Downloading $tag ..."
gh release download "$tag" --pattern "waitwise-raw-data.tar.gz" --pattern "manifest.txt" --dir "$tmp"

# Replace data/raw/ only after the download succeeded
mkdir -p "$tmp/extract"
tar -xzf "$tmp/waitwise-raw-data.tar.gz" -C "$tmp/extract"
(cd "$tmp/extract/raw" && shasum -a 256 -c --quiet "$tmp/manifest.txt")

rm -rf data/raw
mv "$tmp/extract/raw" data/raw
echo "data/raw/ updated from $tag"
