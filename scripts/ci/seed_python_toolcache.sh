#!/usr/bin/env bash
# Seed a job-local Python tool cache with a private copy of one pinned
# interpreter from the shared runner cache (#6222).
#
# Canary only: .github/workflows/collate-changes.yml, container lane.
# Sibling implementations: the fleet runner's toolcache-seed.sh, Tools#6476 and
# UpstreamDrift#17003.
#
# Never hard links: a write under the job cache must not reach the shared one.
# The tree and setup-python's <arch>.complete marker are built in a job-private
# staging directory and published by one rename, so no partial cache is visible.
#
# Usage: seed_python_toolcache.sh <source-root> <destination-root> <X.Y[.Z]>
#
# Exit codes: 2 usage, 3 source missing, 4 source unreadable, 5 source empty,
# 6 no complete entry for the pin, 7 source and destination coincide,
# 8 partial copy, 9 staged tree unusable, 10 publish failed,
# 11 destination not empty.
set -euo pipefail

die() {
  echo "::error::seed_python_toolcache: $2" >&2
  exit "$1"
}

[ $# -eq 3 ] || die 2 "usage: <source-root> <destination-root> <python-version>"
src="$1" dst="$2" pin="$3"
[[ "$pin" =~ ^[0-9]+\.[0-9]+(\.[0-9]+)?$ ]] || die 2 "bad Python pin '$pin'"
[ -n "${GITHUB_ENV:-}" ] && [ -n "${GITHUB_OUTPUT:-}" ] || die 2 "GITHUB_ENV/GITHUB_OUTPUT unset"

[ -e "$src" ] || die 3 "source cache is missing: $src"
[ -d "$src" ] && [ -r "$src" ] && [ -x "$src" ] || die 4 "source cache is unreadable: $src"

# -ef compares device and inode; realpath catches nesting through symlinks.
real_src="$(realpath -- "$src")"
real_dst="$(realpath -m -- "$dst")"
if [ "$src" -ef "$dst" ] || [ -L "$dst" ] ||
  [[ "$real_dst/" == "$real_src/"* || "$real_src/" == "$real_dst/"* ]]; then
  die 7 "source and destination coincide: $src -> $dst"
fi

contents="$(find "$src/" -mindepth 1 -maxdepth 1 -print)" ||
  die 4 "source cache is unreadable: $src"
[ -n "$contents" ] || die 5 "source cache is empty: $src"

case "$(uname -m)" in
  x86_64) arch=x64 ;;
  aarch64) arch=arm64 ;;
  *) die 6 "unsupported architecture $(uname -m)" ;;
esac

# Newest patch of the pin whose entry carries setup-python's marker.
version=""
missing="$src/Python/$pin*/$arch.complete"
shopt -s nullglob
for dir in "$src/Python/$pin" "$src/Python/$pin".*; do
  [ -d "$dir/$arch" ] || continue
  if [ ! -f "$dir/$arch.complete" ]; then
    missing="$dir/$arch.complete"
    continue
  fi
  name="${dir##*/}"
  [[ "$name" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || continue
  version="$(printf '%s\n' "$version" "$name" | sort -V | tail -n 1)"
done
shopt -u nullglob
[ -n "$version" ] || die 6 "no complete Python $pin entry; missing $missing"
entry="$src/Python/$version/$arch"

if [ -e "$dst" ]; then
  occupied="$(find "$dst" -mindepth 1 -maxdepth 1 -print)" || die 11 "cannot list $dst"
  [ -z "$occupied" ] || die 11 "destination is not empty: $dst"
fi

mkdir -p "$(dirname -- "$dst")"
stage="$(mktemp -d "$(dirname -- "$dst")/toolcache-stage.XXXXXX")"
trap 'rm -rf -- "$stage"' EXIT
chmod 755 "$stage"
staged="$stage/Python/$version/$arch"

# Content digests and link targets of a tree, ignoring bytecode.
manifest() (
  cd "$1" || exit 1
  find . -type d -name __pycache__ -prune -o ! -name '*.pyc' -type f -print0 |
    LC_ALL=C sort -z | xargs -0 -r sha256sum || exit 1
  find . -name __pycache__ -prune -o -type l -printf '%p -> %l\n' | LC_ALL=C sort
)

copied=""
for attempt in 1 2; do
  rm -rf -- "$staged"
  mkdir -p "$staged"
  want="$(manifest "$entry")" || die 4 "source entry is unreadable: $entry"
  if cp -a --reflink=auto "$entry/." "$staged/" &&
    got="$(manifest "$staged")" && [ "$got" = "$want" ]; then
    copied=yes
    break
  fi
  echo "::warning::seed_python_toolcache: attempt $attempt left a partial copy of $entry"
done
[ -n "$copied" ] || die 8 "partial copy of $entry after 2 attempts"

# A link leaving the entry would point the job back at a shared tree.
real_staged="$(realpath -- "$staged")"
while IFS= read -r -d '' link; do
  [[ "$(realpath -m -- "$link")" == "$real_staged/"* ]] ||
    die 9 "link ${link#"$staged/"} leaves the cache entry"
done < <(find "$staged" -type l -print0)

probe='import ensurepip, pip, platform, ssl, venv, zlib; print(platform.python_version())'
reported="$(LD_LIBRARY_PATH="$staged/lib" "$staged/bin/python3" -B -c "$probe")" ||
  die 9 "pinned interpreter fails its smoke check: $entry/bin/python3"
[ "$reported" = "$version" ] ||
  die 9 "$entry/bin/python3 reports $reported, expected $version"

# Console scripts name the interpreter they were installed with; re-point them.
shopt -s nullglob
for script in "$staged/bin/"*; do
  [ -f "$script" ] && [ ! -L "$script" ] || continue
  sed -i "1s|^#!$entry/|#!$dst/Python/$version/$arch/|" "$script"
done

touch "$stage/Python/$version/$arch.complete"
# rename(2): atomic, and only replaces an absent or empty directory.
mv -T -- "$stage" "$dst" || die 10 "cannot publish $dst"

for path in "$dst/Python/$version/$arch/bin/python3" "$dst/Python/$version/$arch.complete"; do
  if [ ! -e "$path" ]; then
    rm -rf -- "$dst"
    die 10 "published cache lacks $path"
  fi
done

{
  echo "RUNNER_TOOL_CACHE=$dst"
  echo "AGENT_TOOLSDIRECTORY=$dst"
} >>"$GITHUB_ENV"
printf 'seeded=true\npython_version=%s\n' "$version" >>"$GITHUB_OUTPUT"
echo "seed_python_toolcache: published Python $version ($arch) to $dst"
