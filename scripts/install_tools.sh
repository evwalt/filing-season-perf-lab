#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
version=1.6.1
case "$(uname -s):$(uname -m)" in
  Darwin:x86_64) platform=macos-amd64; suffix=zip ;;
  Darwin:arm64) platform=macos-arm64; suffix=zip ;;
  Linux:x86_64) platform=linux-amd64; suffix=tar.gz ;;
  Linux:aarch64) platform=linux-arm64; suffix=tar.gz ;;
  *) echo 'Unsupported k6 platform.' >&2; exit 2 ;;
esac
mkdir -p tools
cd tools
release="https://github.com/grafana/k6/releases/download/v$version"
archive="k6-v$version-$platform.$suffix"
checksums="k6-v$version-checksums.txt"
download() {
  if [[ ! -f "$2" ]]; then
    curl --fail --location --silent --show-error --retry 2 "$1/$2" -o "$2.part"
    mv "$2.part" "$2"
  fi
}
download "$release" "$archive"
download "$release" "$checksums"
awk -v name="$archive" '$2 == name || $2 == ("*" name) { print; found = 1 } END { if (!found) exit 1 }' \
  "$checksums" | shasum -a 256 -c -
directory="k6-v$version-$platform"
if [[ ! -x "$directory/k6" ]]; then
  if [[ "$suffix" == zip ]]; then unzip -oq "$archive"; else tar xzf "$archive"; fi
fi
ln -sfn "$directory/k6" k6
if [[ ${1:-} != --k6-only ]]; then
  jmeter=apache-jmeter-5.6.3
  release=https://archive.apache.org/dist/jmeter/binaries
  download "$release" "$jmeter.tgz"
  download "$release" "$jmeter.tgz.sha512"
  shasum -a 512 -c "$jmeter.tgz.sha512"
  if [[ ! -x "$jmeter/bin/jmeter" ]]; then tar xzf "$jmeter.tgz"; fi
  ln -sfn "$jmeter/bin/jmeter" jmeter
fi
