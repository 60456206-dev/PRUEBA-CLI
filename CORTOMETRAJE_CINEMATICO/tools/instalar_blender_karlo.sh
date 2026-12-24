#!/usr/bin/env bash
# Distribución oficial para Codespaces y el servidor de producción.
set -euo pipefail
version=4.5.18
base="blender-$version-linux-x64"
root="$HOME/.local/opt"
bin="$HOME/.local/bin"
check() {
  "$1" --version | grep -E '^Blender 4\.5\.[[:digit:]]+' >/dev/null
}
if [[ -n "${TIKTOK_BLENDER:-}" ]]; then
  check "$TIKTOK_BLENDER"
  exit
fi
if command -v blender >/dev/null && check blender; then exit 0; fi
[[ "$(uname -sm)" == "Linux x86_64" ]] || { echo "Se requiere Blender 4.5 LTS para esta plataforma." >&2; exit 1; }
mkdir -p "$root" "$bin"
if [[ -e "$bin/blender" || -L "$bin/blender" ]]; then
  check "$bin/blender" || { echo "Configura TIKTOK_BLENDER para elegir una instalación 4.5." >&2; exit 1; }
  exit 0
fi
if [[ ! -e "$root/$base" ]]; then
  tmp=$(mktemp -d "$root/.blender-XXXXXXXX")
  trap 'rm -rf -- "$tmp"' EXIT
  cd "$tmp"
  curl --fail --location --retry 3 --output "$base.tar.xz" "https://download.blender.org/release/Blender4.5/$base.tar.xz"
  printf '%s  %s\n' '1109ac2261edee8d1074283ddefc6f150a7590e1d6c73ac00144ce64cc81ffad' "$base.tar.xz" | sha256sum --check
  tar -xf "$base.tar.xz"
  check "$base/blender"
  mv -T "$base" "$root/$base"
fi
check "$root/$base/blender"
ln -s "$root/$base/blender" "$bin/blender"
