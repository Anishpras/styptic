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
curl -fsSL -o "$tmp/styptic-$t.tar.gz" "$base/styptic-$t.tar.gz"
curl -fsSL -o "$tmp/SHA256SUMS" "$base/SHA256SUMS"
cd "$tmp"
grep " styptic-$t.tar.gz\$" SHA256SUMS > want
if command -v sha256sum >/dev/null; then sha256sum -c want >/dev/null; else shasum -a 256 -c want >/dev/null; fi
tar -xzf "styptic-$t.tar.gz"
mkdir -p "$dir"
mv styptic "$dir/styptic"
echo "Installed $("$dir/styptic" --version) to $dir/styptic"
case ":$PATH:" in *":$dir:"*) ;; *) echo "Add $dir to your PATH to run it by name." ;; esac
