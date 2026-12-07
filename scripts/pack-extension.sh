#!/bin/sh
# Rebuild web/public/findintern-extension.zip from extension/ (a test checks they match).
set -eu
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cp -r extension "$tmp/findintern-extension"
find "$tmp" -exec touch -t 202601010000 {} +
rm -f web/public/findintern-extension.zip
(cd "$tmp" && zip -qrX - findintern-extension) > web/public/findintern-extension.zip
echo "Packed web/public/findintern-extension.zip"
