#!/usr/bin/env bash
# Build the .deb for Ubuntu/Debian (amd64, Python 3.11-3.14).
#
# The package contains:
#   /usr/bin/tubemaxx                     launcher
#   /usr/share/tubemaxx/                  UI + backend Python packages, artwork
#   /usr/share/tubemaxx/wheels/           FastAPI/yt-dlp wheels (cp311-cp314)
#   /usr/share/applications/, icons/, metainfo/
#
# The private backend environment (/usr/lib/tubemaxx/venv) is created by
# the postinst script on the target machine, for its system Python.
# Shipping a pre-built venv only works when the target Python minor
# version matches the build machine's -- otherwise the backend dies
# with "No module named uvicorn".
#
# System dependencies stay system packages: GTK4, PyGObject, FFmpeg.
set -euo pipefail
cd "$(dirname "$0")/.."

PACKAGE_NAME="tubemaxx"
PACKAGE_VERSION="1.0.3"
PACKAGE_ARCHITECTURE="amd64"
SUPPORTED_PYTHON_VERSIONS="3.11 3.12 3.13 3.14"
BUILD_DIRECTORY="build/deb"
STAGING_DIRECTORY="$BUILD_DIRECTORY/staging"
OUTPUT_FILE="build/${PACKAGE_NAME}_${PACKAGE_VERSION}_${PACKAGE_ARCHITECTURE}.deb"

rm -rf "$BUILD_DIRECTORY"
mkdir -p "$STAGING_DIRECTORY" build

echo "==> Installing application files with Meson"
meson setup "$BUILD_DIRECTORY/meson" --prefix=/usr --libdir=lib > /dev/null
DESTDIR="$PWD/$STAGING_DIRECTORY" meson install -C "$BUILD_DIRECTORY/meson" > /dev/null

echo "==> Downloading backend wheels for Python $SUPPORTED_PYTHON_VERSIONS"
WHEELS_DIRECTORY="$STAGING_DIRECTORY/usr/share/tubemaxx/wheels"
mkdir -p "$WHEELS_DIRECTORY"
# A throwaway venv provides a current pip for cross-version downloads.
python3 -m venv "$BUILD_DIRECTORY/download-venv"
DOWNLOAD_PIP="$BUILD_DIRECTORY/download-venv/bin/pip"
"$DOWNLOAD_PIP" install --quiet --upgrade pip
for python_version in $SUPPORTED_PYTHON_VERSIONS; do
    "$DOWNLOAD_PIP" download --quiet -r backend-requirements.txt \
        --dest "$WHEELS_DIRECTORY" --only-binary=:all: \
        --python-version "$python_version" \
        --abi "cp${python_version/./}" \
        --platform manylinux2014_x86_64 \
        --platform manylinux_2_17_x86_64 \
        --platform manylinux_2_28_x86_64 \
        --platform manylinux_2_34_x86_64
done
echo "    $(ls "$WHEELS_DIRECTORY" | wc -l) wheels, $(du -sh "$WHEELS_DIRECTORY" | cut -f1)"

echo "==> Writing package metadata"
mkdir -p "$STAGING_DIRECTORY/DEBIAN"
cp packaging/debian/postinst packaging/debian/postrm "$STAGING_DIRECTORY/DEBIAN/"
chmod 755 "$STAGING_DIRECTORY/DEBIAN/postinst" "$STAGING_DIRECTORY/DEBIAN/postrm"
INSTALLED_SIZE_KB="$(du -sk "$STAGING_DIRECTORY" | cut -f1)"
cat > "$STAGING_DIRECTORY/DEBIAN/control" <<CONTROL
Package: $PACKAGE_NAME
Version: $PACKAGE_VERSION
Section: video
Priority: optional
Architecture: $PACKAGE_ARCHITECTURE
Depends: python3 (>= 3.11), python3-venv, python3-gi, python3-gi-cairo, gir1.2-gtk-4.0, ffmpeg
Installed-Size: $INSTALLED_SIZE_KB
Maintainer: IMAGLIN <https://imaglin.me/>
Homepage: https://imaglin.me/
Description: Download Videos from Anywhere
 TubeMaxx is a YouTube downloader with a clean, modern GTK4 interface.
 Paste a link, pick a format and quality, download. Video up to 8K,
 audio up to 320 kbps, whole playlists, 12 themes, no sign-up and
 no tracking.
CONTROL

echo "==> Building $OUTPUT_FILE"
chmod 755 "$STAGING_DIRECTORY" "$STAGING_DIRECTORY/DEBIAN"
dpkg-deb --root-owner-group --build "$STAGING_DIRECTORY" "$OUTPUT_FILE" > /dev/null
echo "Built $OUTPUT_FILE ($(du -h "$OUTPUT_FILE" | cut -f1))"
echo "Install it with:  sudo apt install ./$OUTPUT_FILE"
