#!/usr/bin/env bash
# Construit le paquet Ubuntu / Debian installable : dist/audiocomp_<version>_amd64.deb
#
#   pip install -r requirements.txt pyinstaller
#   bash packaging/build_deb.sh
#
# Installation : double-clic sur le .deb, ou  sudo apt install ./dist/audiocomp_<version>_amd64.deb
# (apt installe aussi ffmpeg et les bibliothèques système nécessaires).
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION=$(python3 -c "import re;print(re.search(r'__version__ = \"([^\"]+)\"', open('core.py', encoding='utf-8').read()).group(1))")
ARCH=$(dpkg --print-architecture)
PKG=build/deb/audiocomp_${VERSION}_${ARCH}

pyinstaller --noconfirm --clean --distpath dist --workpath build/pyinstaller packaging/audiocomp.spec

rm -rf "$PKG"
mkdir -p "$PKG/DEBIAN" "$PKG/opt" "$PKG/usr/bin" "$PKG/usr/share/applications" \
         "$PKG/usr/share/icons/hicolor/512x512/apps" "$PKG/usr/share/doc/audiocomp"
cp -a dist/audiocomp "$PKG/opt/audiocomp"
ln -s /opt/audiocomp/audiocomp "$PKG/usr/bin/audiocomp"
install -m 644 packaging/audiocomp.desktop "$PKG/usr/share/applications/audiocomp.desktop"
install -m 644 assets/icon.png "$PKG/usr/share/icons/hicolor/512x512/apps/audiocomp.png"
install -m 644 LICENSE "$PKG/usr/share/doc/audiocomp/copyright"

SIZE=$(du -sk "$PKG" | cut -f1)
cat > "$PKG/DEBIAN/control" <<CONTROL
Package: audiocomp
Version: ${VERSION}
Section: sound
Priority: optional
Architecture: ${ARCH}
Installed-Size: ${SIZE}
Depends: ffmpeg, libc6 (>= 2.39), libstdc++6, zlib1g, libbz2-1.0, liblzma5, libffi8, libexpat1, libssl3t64 | libssl3, libglib2.0-0t64 | libglib2.0-0, libdbus-1-3, libfontconfig1, libfreetype6, libx11-6, libx11-xcb1, libxcb1, libxkbcommon0, libxkbcommon-x11-0, libxcb-cursor0, libxcb-icccm4, libxcb-image0, libxcb-keysyms1, libxcb-randr0, libxcb-render-util0, libxcb-render0, libxcb-shape0, libxcb-shm0, libxcb-sync1, libxcb-xfixes0, libxcb-xkb1, libxcb-util1, libegl1, libgl1, libwayland-client0, libwayland-cursor0, libwayland-egl1
Maintainer: Yacine Boufala <boufala.yacine.pro@gmail.com>
Homepage: https://github.com/Mockingbird01001/audio-compression
Description: Compression audio quasi transparente
 Réduit la taille des fichiers audio sans différence audible prédite et
 mesure la dégradation avec un modèle psychoacoustique. Application
 graphique à glisser-déposer et ligne de commande.
CONTROL

cat > "$PKG/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
command -v update-desktop-database >/dev/null && update-desktop-database -q /usr/share/applications || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t /usr/share/icons/hicolor || true
exit 0
POST
cp "$PKG/DEBIAN/postinst" "$PKG/DEBIAN/postrm"
chmod 755 "$PKG/DEBIAN/postinst" "$PKG/DEBIAN/postrm"

dpkg-deb --root-owner-group -Zxz --build "$PKG" "dist/audiocomp_${VERSION}_${ARCH}.deb"
echo "Paquet : dist/audiocomp_${VERSION}_${ARCH}.deb"
