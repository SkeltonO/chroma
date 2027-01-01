# macOS Notarization Guide for CHROMA

## Prerequisites
- Apple Developer Program membership ($99/year)
- Developer ID Application certificate
- App Store Connect API key (Issuer ID, Key ID, Private Key .p8)
- Xcode 15+ with notarytool
- macOS 13+ for notarization service

## Current State (v1.1.1)
The OFX bundle is ad-hoc signed only:
codesign --force --sign - build/ofx/FilmLab.ofx.bundle
codesign --verify --strict build/ofx/FilmLab.ofx.bundle

## Notarization Workflow
### 1. Prepare the Bundle
./ofx/build.sh
codesign --verify --deep --strict build/ofx/FilmLab.ofx.bundle

### 2. Create Notarization Profile
xcrun notarytool store-credentials CHROMA_NOTARY --apple-id developer@example.com --team-id TEAMID123456 --password app-specific-password

### 3. Submit for Notarization
ditto -c -k --keepParent build/ofx/FilmLab.ofx.bundle FilmLab.ofx.bundle.zip
xcrun notarytool submit FilmLab.ofx.bundle.zip --keychain-profile CHROMA_NOTARY --wait

### 4. Staple the Ticket
xcrun stapler staple build/ofx/FilmLab.ofx.bundle
xcrun stapler validate build/ofx/FilmLab.ofx.bundle
spctl --assess --type execute build/ofx/FilmLab.ofx.bundle

### 5. Package with Notarized Bundle
python3 -m tools.package_release
bash packaging/build-gui.sh
