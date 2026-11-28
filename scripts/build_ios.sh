#!/bin/bash
set -euo pipefail
repo_root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$repo_root"
if [[ "$(uname -s)" != Darwin ]]; then
    echo '需要 macOS 和 Xcode。Linux 只能检查资源与平台无关的代码。' >&2
    exit 1
fi
python3 scripts/prepare_game.py --check
if [[ "${1:-}" == --simulator ]]; then
    xcodebuild -project ios/LivingWithSister.xcodeproj -scheme LivingWithSister \
        -configuration Debug -destination 'generic/platform=iOS Simulator' \
        -derivedDataPath build CODE_SIGNING_ALLOWED=NO build
    echo "$repo_root/build/Build/Products/Debug-iphonesimulator/LivingWithSister.app"
else
    xcodebuild -project ios/LivingWithSister.xcodeproj -scheme LivingWithSister \
        -configuration Release -destination 'generic/platform=iOS' \
        -derivedDataPath build CODE_SIGNING_ALLOWED=NO build
    package_dir="$(mktemp -d "$repo_root/build/ipa.XXXXXX")"
    trap 'rm -rf "$package_dir"' EXIT
    mkdir -p "$package_dir/Payload"
    ditto build/Build/Products/Release-iphoneos/LivingWithSister.app "$package_dir/Payload/LivingWithSister.app"
    rm -f build/LivingWithSister-unsigned.ipa
    (cd "$package_dir" && /usr/bin/zip -qry "$repo_root/build/LivingWithSister-unsigned.ipa" Payload)
    echo "未签名 IPA（安装前需重签）: $repo_root/build/LivingWithSister-unsigned.ipa"
fi
