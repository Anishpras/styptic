#!/bin/sh
# Installs the latest styptic release into ~/.local/bin (or $STYPTIC_BIN).
set -eu
repo=Anishpras/styptic
case "$(uname -sm)" in
  "Darwin arm64") t=macos-arm64 ;;
  "Linux x86_64") t=linux-x86_64 ;;
  "Linux aarch64") t=linux-arm64 ;;
  *) echo "styptic: no build for $(uname -sm)" >&2; exit 1 ;;
esac
dir=${STYPTIC_BIN:-$HOME/.local/bin}
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
base=https://github.com/$repo/releases/latest/download
get() { curl -fsSL --connect-timeout 10 --speed-limit 1000 --speed-time 15 --retry 4 --retry-all-errors -o "$tmp/$1" "$base/$1"; }
echo "Downloading styptic for $t..."
get "styptic-$t.tar.gz"
get SHA256SUMS
cd "$tmp"
grep " styptic-$t.tar.gz\$" SHA256SUMS > want
if command -v sha256sum >/dev/null; then sha256sum -c want >/dev/null; else shasum -a 256 -c want >/dev/null; fi
tar -xzf "styptic-$t.tar.gz"
mkdir -p "$dir"
mv styptic "$dir/styptic"
echo "Installed $("$dir/styptic" --version) to $dir/styptic"
case ":$PATH:" in *":$dir:"*) ;; *) echo "Add $dir to your PATH to run it by name." ;; esac
