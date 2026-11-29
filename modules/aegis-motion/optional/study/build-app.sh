#!/bin/sh
set -eu

study=$(CDPATH= cd "$(dirname "$0")" && pwd -P)
scratch="$study/build"
swift build --build-system native --package-path "$study" --scratch-path "$scratch" \
    --configuration release --product AegisStudy >&2
bin=$(swift build --build-system native --package-path "$study" --scratch-path "$scratch" \
    --configuration release --show-bin-path)

stage=$(mktemp -d "$scratch/bundle.XXXXXX")
app="$stage/Aegis Study.app"
trap 'rm -rf "$stage"' EXIT
mkdir -p "$app/Contents/MacOS"
install -m 755 "$bin/AegisStudy" "$app/Contents/MacOS/AegisStudy"
install -m 644 "$study/Info.plist" "$app/Contents/Info.plist"
plutil -lint "$app/Contents/Info.plist" >&2
codesign --sign - "$app" >&2
codesign --verify --strict "$app"
trap - EXIT
printf '%s\n' "$app"
