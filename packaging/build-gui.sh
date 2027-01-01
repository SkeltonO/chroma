#!/bin/bash
# Run on macOS after python3 -m tools.package_release
set -euo pipefail
version=$(python3 -c 'from filmlab import __version__; print(__version__)')
name=CHROMA-v$version
out="$PWD/build/gui-$version"
mkdir -p "$out"
tmp=$(mktemp -d "$PWD/build/gui.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT
for os in macOS-universal Windows-x64 Linux-x86_64; do
    unzip -q "build/releases/$name/$name-$os.zip" -d "$tmp/$os"
    src="$tmp/$os/$name"
    case "$os" in
        macOS*)
            root="$tmp/root"
            setup="$root/Library/Application Support/CHROMA/Setup"
            mkdir -p "$root/Library/OFX/Plugins" "$setup"
            cp -R "$src/FilmLab.ofx.bundle" "$root/Library/OFX/Plugins/"
            cp -R "$src"/{install.sh,Tools,dctl,docs,README.md,LICENSE,NOTICE,ofx} "$setup/"
            printf '<plist version="1.0"><array/></plist>\n' >"$tmp/components.plist"
            # Keep Finder metadata and AppleDouble sidecars out of the staged payload.
            xattr -cr "$root"
            pkgbuild --root "$root" --identifier com.skeltono.filmlab.setup --version "$version" \
                --component-plist "$tmp/components.plist" --ownership recommended \
                --scripts packaging/mac --install-location / "$out/$name-$os.pkg"
            ;;
        Windows*)
            cp packaging/setup.{cmd,ps1} "$src/"
            (cd "$tmp/$os" && zip -qr "$tmp/windows.zip" "$name")
            mv "$tmp/windows.zip" "$out/$name-$os-Setup.zip"
            ;;
        Linux*)
            cp packaging/setup.run "$src/"
            printf '#!/bin/sh\nexec zenity --password --title="CHROMA | Administrator password for sudo"\n' >"$src/askpass"
            chmod +x "$src/askpass"
            sed -i '' 's/then sudo /then sudo -A /g;s/! sudo /! sudo -A /g' "$src/install.sh"
            COPYFILE_DISABLE=1 tar -czf "$out/$name-$os-Setup.tar.gz" -C "$tmp/$os" "$name"
            ;;
    esac
done
(cd "$out" && shasum -a 256 *.pkg *.zip *.tar.gz >GUI-SHA256SUMS.txt)
