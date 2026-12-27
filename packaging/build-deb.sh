#!/usr/bin/env bash
# Builds dist/redemption-sky_<version>_amd64.deb. Needs gcc, make and dpkg-deb.
# Works in a fresh temporary folder that the system cleans by itself.
set -euo pipefail
cd "$(dirname "$0")/.."
make -s
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' src/redemption_sky/__init__.py)
root=$(mktemp -d)
chmod 755 "$root"
lib="$root/usr/lib/redemption-sky"
install -d "$lib/redemption_sky/data" "$root/DEBIAN" "$root/usr/bin" "$root/usr/share/doc/redemption-sky"
install -m644 src/redemption_sky/*.py "$lib/redemption_sky/"
install -m644 src/redemption_sky/data/* "$lib/redemption_sky/data/"
install -m644 src/redemption_sky/librender.so "$lib/redemption_sky/"
strip --strip-unneeded "$lib/redemption_sky/librender.so"
install -Dm644 packaging/redemption-sky.service "$root/usr/lib/systemd/user/redemption-sky.service"
install -m644 README.md "$root/usr/share/doc/redemption-sky/"
cat LICENSE THIRD-PARTY.md > "$root/usr/share/doc/redemption-sky/copyright"
install -m755 packaging/launcher.py "$root/usr/bin/redemption-sky"
install -m755 packaging/prerm "$root/DEBIAN/prerm"
cat > "$root/DEBIAN/control" <<CTL
Package: redemption-sky
Version: $version
Section: gnome
Priority: optional
Architecture: amd64
Depends: python3 (>= 3.12), python3-numpy, python3-pil, python3-gi, gsettings-desktop-schemas, libgomp1, libc6 (>= 2.35)
Recommends: gnome-shell
Maintainer: Diego Ramos Lama <359079570+starwave-creator@users.noreply.github.com>
Installed-Size: $(du -sk "$root/usr" | cut -f1)
Description: Wallpaper that follows the real sun, moon, stars and weather
 Draws an original desert landscape for the current time and place and
 updates the GNOME wallpaper by itself.
CTL
mkdir -p dist
dpkg-deb --root-owner-group --build "$root" "dist/redemption-sky_${version}_amd64.deb"
