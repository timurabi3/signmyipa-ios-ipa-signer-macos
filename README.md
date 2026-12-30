# SignMyIPA — IPA Signer for macOS

**Re-sign iOS `.ipa` files on your Mac with your own `.p12` certificate and `.mobileprovision` — drag, drop, signed.**

## Overview

<p align="center">
  <img src="assets/hero-macbook.jpg" alt="SignMyIPA, a native macOS IPA signer, open on a MacBook Air with an iPhone connected over USB-C" width="100%">
</p>

<p align="center">
  <img src="assets/app-window.jpg" alt="SignMyIPA window: drop an IPA, pick a .p12 certificate and a .mobileprovision profile, then Sign IPA" width="420">
</p>


**SignMyIPA** is a native macOS utility for signing and repackaging iOS `.ipa` files. It handles the full code-signing pipeline for developers, security researchers, and power users who need to sideload apps outside the App Store ecosystem — whether for testing, enterprise distribution, or preserving legacy applications whose certificates have expired.

## Why IPA Signing Matters

Every iOS application must carry a valid cryptographic signature before the operating system will execute it. This is enforced at the kernel level by Apple's **AMFI** (Apple Mobile File Integrity). Without a valid signature chain — binary → certificate → provisioning profile → device UDID — iOS refuses to install or launch the app. SignMyIPA automates the entire binding process, eliminating the manual `codesign`/`zip`/`verify` loop that developers normally endure.

## What It Does

| Step | Description |
|------|-------------|
| **Certificate Injection** | Embeds `.p12` developer or enterprise signing certificates into the IPA's `_CodeSignature` bundle |
| **Provisioning Binding** | Attaches `.mobileprovision` profiles matched to the signing identity, ensuring device UDID coverage |
| **Entitlement Handling** | Preserves, strips, or rewrites `entitlements.plist` during re-sign — critical for capabilities like push notifications, HealthKit, and iCloud |
| **Bundle Structure Validation** | Verifies `Info.plist` integrity, checks binary architecture (arm64/arm64e), and validates `Frameworks/` nested bundle signing |
| **Drag-and-Drop Interface** | Native macOS UI — drop an unsigned `.ipa`, pick your cert, get a signed output |

## Technical Workflow

```
┌─────────────────┐
│  Input .ipa      │  Unsigned or expired-signature IPA
└────────┬────────┘
         ▼
┌─────────────────┐
│  Unzip + Parse   │  Extract Payload/, read Info.plist & entitlements
└────────┬────────┘
         ▼
┌─────────────────┐
│  Identity Load   │  Parse .p12 certificate chain, validate against keychain
└────────┬────────┘
         ▼
┌─────────────────┐
│  Profile Match   │  Cross-reference .mobileprovision → cert → device set
└────────┬────────┘
         ▼
┌─────────────────┐
│  Code Sign       │  Run codesign --deep --force on app binary + all frameworks
└────────┬────────┘
         ▼
┌─────────────────┐
│  Repack + Verify │  Re-zip as .ipa, run codesign --verify --deep
└────────┬────────┘
         ▼
┌─────────────────┐
│  Output .ipa     │  Signed, installable via Finder/AltStore/Xcode/Configurator
└─────────────────┘
```

## Supported Certificates

- **Apple Development** — for personal device sideloading (7-day expiry without paid account)
- **Apple Distribution** — for App Store submission
- **Enterprise (In-House)** — for internal corporate distribution without App Store
- **Ad-Hoc** — for limited device-set testing distributions

## Platform Requirements

| Component | Minimum |
|-----------|---------|
| **macOS** | 12.0 (Monterey) or later |
| **Architecture** | Apple Silicon (arm64) |
| **Xcode** | Not required — uses system `codesign` and Security framework |
| **Keychain** | Certificates must be installed in login keychain |

## Installation

Download [SignMyIPA-macOS.zip](https://github.com/timurabi3/signmyipa-ios-ipa-signer-macos/releases/download/v1.0.1/SignMyIPA-macOS.zip) for Apple silicon, or use Homebrew.

```bash
brew install --cask timurabi3/tap/signmyipa
```

**Package 1.0.1** fixes a distribution error. An extra icon is now stored with the artwork outside the app. The original ad hoc signature, executable, application icon and metadata are unchanged. The app still reports **0.0.0** with no separate build number. This build has no Apple notarization. Leave macOS protections enabled if it won't open.

### Verify a download

From the directory containing the ZIP and [SHA256SUMS](https://github.com/timurabi3/signmyipa-ios-ipa-signer-macos/releases/download/v1.0.1/SHA256SUMS), run the following commands in order. Extract into a fresh directory.

```bash
shasum -a 256 -c SHA256SUMS &&
  mkdir SignMyIPA-check &&
  ditto -x -k SignMyIPA-macOS.zip SignMyIPA-check &&
  codesign --verify --deep --strict SignMyIPA-check/SignMyIPA.app
```

### Install without opening the app

Review the [installer](https://github.com/timurabi3/signmyipa-ios-ipa-signer-macos/blob/v1.0.1/install.sh) before running it.

```bash
curl -q -fsSL https://raw.githubusercontent.com/timurabi3/signmyipa-ios-ipa-signer-macos/v1.0.1/install.sh | NO_OPEN=1 /bin/bash
```

The installer pins the release and checksum, verifies the app before and after the move and refuses to replace unknown files. Quit SignMyIPA before upgrading. The default destination is `/Applications`. To install in your own Applications folder, add `INSTALL_DIR="$HOME/Applications"` alongside `NO_OPEN=1`. Omit `NO_OPEN=1` to request a normal launch after installation.

Upgrading the original 1.0.0 package saves the previous app in a private folder next to the destination. The installer prints that folder's path. If final verification fails, the installer tries to restore the previous app and reports where to find it if the destination has changed. To undo a successful update, quit the app, move the new copy aside and move the saved copy back.

### Packaging checks

On an Apple silicon Mac with Python 3.9 or later, run `python3 scripts/package.py SignMyIPA-macOS.zip` from a clean checkout to recreate the distribution archive. This command checks the original files, verifies the signature and checks the extracted result. It refuses to overwrite an existing ZIP. Run `python3 tests/test_installer.py` for the offline installer tests in temporary folders. Neither command launches the app.

## Security Note

SignMyIPA runs entirely on-device. No network calls. No telemetry. No third-party services. Your certificates and provisioning profiles never leave your machine. Signing an IPA with your certificate cryptographically binds your Apple Developer identity to that binary — only sign IPAs you trust and have the right to distribute.

## License

Proprietary. All rights reserved.
