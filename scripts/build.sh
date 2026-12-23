#!/usr/bin/env bash
# 橘汁 3.0.8.0 去广告独立版构建脚本（Linux / WSL / GitHub Actions ubuntu-latest）
# 流程：apktool 反编译 -> patch_smali.py 打补丁 -> apktool 回编 -> zipalign -> apksigner 签名
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASE_APK="${BASE_APK:-$ROOT/base/juzhi-3.0.8.0-base.apk}"
WORK="${WORK:-$ROOT/work}"
DIST="$ROOT/dist"
KEYS="$ROOT/keys"
KEYSTORE="${KEYSTORE:-$KEYS/juzhi-clean.jks}"
KS_PASS="${KS_PASS:-juzhiclean123}"
KS_ALIAS="${KS_ALIAS:-juzhiclean}"
APKTOOL_JAR="${APKTOOL_JAR:-$ROOT/tools/apktool.jar}"

[ -f "$BASE_APK" ] || { echo "base apk missing: $BASE_APK"; exit 1; }

# ---- locate Android SDK build-tools ----
SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
if [ -z "$SDK" ] || [ ! -d "$SDK/build-tools" ]; then
  for d in /usr/local/lib/android/sdk /usr/lib/android-sdk "$HOME/Android/Sdk"; do
    if [ -d "$d/build-tools" ]; then SDK="$d"; break; fi
  done
fi
[ -d "$SDK/build-tools" ] || { echo "Android SDK not found"; exit 1; }
BT_VER="$(ls "$SDK/build-tools" | grep -E '^[0-9]+(\.[0-9]+)*$' | sort -V | tail -1)"
BT="$SDK/build-tools/$BT_VER"
echo "SDK=$SDK build-tools=$BT_VER"

# ---- apktool jar (auto download: 2.9.3, needed for aapt2 resource build) ----
if [ ! -f "$APKTOOL_JAR" ]; then
  mkdir -p "$(dirname "$APKTOOL_JAR")"
  URL="https://github.com/iBotPeaches/Apktool/releases/download/v2.9.3/apktool_2.9.3.jar"
  echo "downloading apktool 2.9.3 ..."
  if ! curl -fsSL --max-time 120 -o "$APKTOOL_JAR" "$URL"; then
    echo "direct github failed, trying gh-proxy ..."
    curl -fsSL --max-time 120 -o "$APKTOOL_JAR" "https://gh-proxy.com/$URL"
  fi
fi
apktool_cmd() { java -Xmx3g -Dfile.encoding=utf-8 -jar "$APKTOOL_JAR" "$@"; }

rm -rf "$WORK"
mkdir -p "$WORK" "$DIST" "$KEYS"

echo "[1/5] apktool decode"
apktool_cmd d -f "$BASE_APK" -o "$WORK/dec"

echo "[2/5] patch smali"
python3 "$ROOT/scripts/patch_smali.py" "$WORK/dec"

echo "[3/5] apktool build"
apktool_cmd b "$WORK/dec" -o "$WORK/juzhi-unsigned.apk"

echo "[4/5] zipalign + sign"
"$BT/zipalign" -f -p 4 "$WORK/juzhi-unsigned.apk" "$WORK/juzhi-aligned.apk"
if [ ! -f "$KEYSTORE" ]; then
  echo "generating signing key"
  keytool -genkeypair -keystore "$KEYSTORE" -storepass "$KS_PASS" -keypass "$KS_PASS" \
    -alias "$KS_ALIAS" -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=JuzhiClean, OU=Local, O=Local, L=Local, ST=Local, C=CN" >/dev/null 2>&1
fi
VER="$("$BT/aapt" dump badging "$BASE_APK" | sed -n "s/^package:.*versionName='\([^']*\)'.*/\1/p" | head -1)"
VER="${VER:-3.0.8.0}"
OUT="$DIST/JuzhiClean-${VER}.apk"
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-pass "pass:$KS_PASS" --key-pass "pass:$KS_PASS" \
  --ks-key-alias "$KS_ALIAS" --out "$OUT" "$WORK/juzhi-aligned.apk"

echo "[5/5] verify"
"$BT/apksigner" verify --verbose --print-certs "$OUT" | head -12
"$BT/aapt" dump badging "$OUT" | grep -E '^package:|^sdkVersion|^targetSdk|^application-label:' || true
sha256sum "$OUT"
ls -l "$OUT"