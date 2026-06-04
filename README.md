# SignMyIPA

<div align="center">
  <img src="SignMyIPA.app/Contents/Resources/AppIcon.icns" width="128" alt="SignMyIPA" />
</div>

## Overview

**SignMyIPA** is a native macOS utility that streamlines the process of signing and repackaging iOS `.ipa` files. Built for developers and power users who need to sideload apps outside the App Store ecosystem, it provides identity injection, provisioning profile binding, and certificate management — all from a single drag-and-drop interface.

## What It Does

IPA signing is the cryptographic binding step that makes iOS trust an application binary. Without valid signing, an `.ipa` file is rejected by iOS on install. SignMyIPA automates the full pipeline:

- **Identity Injection** — embeds developer or enterprise certificates into the IPA bundle
- **Provisioning Binding** — attaches `.mobileprovision` profiles to match signing identity
- **Entitlement Patching** — rewrites or preserves entitlements during re-sign
- **Bundle Validation** — checks signature integrity and bundle structure before delivery

## Use Cases

| Scenario | Description |
|----------|-------------|
| **Sideloading** | Sign apps for personal device deployment via AltStore, SideStore, or Xcode |
| **Enterprise Distribution** | Re-sign in-house builds with corporate certificates |
| **Testing** | Rapidly iterate on test builds without Xcode overhead |
| **Legacy App Preservation** | Re-sign older IPAs that have expired certificates |

## Platform

- **OS:** macOS (native `.app` bundle)
- **Architecture:** Universal Binary
- **Minimum Version:** macOS 12.0+

## Installation

1. Download the latest `.app` bundle from [Releases](https://github.com/timurabi3/signmyipa/releases)
2. Move `SignMyIPA.app` to `/Applications`
3. Right-click → **Open** (first launch requires Gatekeeper bypass for unsigned dev tools)

```bash
# Or via terminal
xattr -cr /Applications/SignMyIPA.app
open /Applications/SignMyIPA.app
```

## How It Works

```
┌──────────────┐     ┌─────────────────┐     ┌──────────────────┐
│  Input .ipa  │ ──▶ │  SignMyIPA.app  │ ──▶ │  Signed .ipa     │
│  (unsigned)  │     │                 │     │  (installable)   │
└──────────────┘     │ • Cert parsing  │     └──────────────────┘
                     │ • Prov profile  │
                     │ • Entitlements  │
                     │ • Code sign     │
                     └─────────────────┘
```

## Security Note

This tool is intended for legitimate development, testing, and enterprise distribution workflows. Signing an IPA with a valid certificate binds your Apple Developer identity to that binary — use responsibly.

## License

Proprietary. All rights reserved.

---

*Built for the macOS toolchain ecosystem.*
