#!/usr/bin/env python3
"""Patch 橘汁 3.0.8.0 apktool-decoded smali: force ads off, block update prompts.

Usage: python3 patch_smali.py <decoded_dir>
Raises if a target method is missing, so a new app version fails loudly.
"""
import os
import re
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else os.path.expanduser("~/juzhi-clean/dec")
patched = []


def locate(rel):
    hits = []
    for d in sorted(os.listdir(ROOT)):
        if d.startswith("smali"):
            p = os.path.join(ROOT, d, rel)
            if os.path.isfile(p):
                hits.append(p)
    if len(hits) != 1:
        raise SystemExit(f"locate {rel}: expected 1 file, got {hits}")
    return hits[0]


def find_block(text, name, sig):
    pat = re.compile(r"^\.method\s+[^\n]*\b" + re.escape(name + sig) + r"\s*$", re.M)
    ms = list(pat.finditer(text))
    if len(ms) != 1:
        raise SystemExit(f"method {name}{sig}: expected 1 match, got {len(ms)}")
    m = ms[0]
    end = text.find("\n.end method", m.end())
    if end < 0:
        raise SystemExit(f"method {name}{sig}: no .end method")
    end += len("\n.end method")
    return m.start(), m.end(), end


def replace_body(rel, name, sig, body):
    p = locate(rel)
    text = open(p, encoding="utf-8").read()
    s, e, end = find_block(text, name, sig)
    hdr = text[s:e]
    new = hdr + "\n" + body.strip("\n") + "\n.end method"
    text = text[:s] + new + text[end:]
    open(p, "w", encoding="utf-8").write(text)
    patched.append(f"{rel} :: {name}{sig}")


def stub_void(rel, name, sig):
    replace_body(rel, name, sig, "    .locals 0\n\n    return-void")


def stub_false(rel, name, sig):
    replace_body(rel, name, sig, "    .locals 1\n\n    const/4 v0, 0x0\n\n    return v0")


def hide_view_set_visible(rel):
    replace_body(
        rel, "setVisible", "(Z)V",
        "    .locals 1\n\n"
        "    const/16 v0, 0x8\n\n"
        "    invoke-virtual {p0, v0}, Landroid/view/View;->setVisibility(I)V\n\n"
        "    return-void",
    )


def stub_oncreate_finish(rel, super_cls):
    p = locate(rel)
    text = open(p, encoding="utf-8").read()
    s, e, end = find_block(text, "onCreate", "(Landroid/os/Bundle;)V")
    hdr = text[s:e].splitlines()[0]
    new = (
        hdr + "\n"
        "    .locals 0\n\n"
        f"    invoke-super {{p0, p1}}, {super_cls}->onCreate(Landroid/os/Bundle;)V\n\n"
        "    invoke-virtual {p0}, Landroid/app/Activity;->finish()V\n\n"
        "    return-void\n.end method"
    )
    text = text[:s] + new + text[end:]
    open(p, "w", encoding="utf-8").write(text)
    patched.append(f"{rel} :: onCreate(Bundle)V -> super+finish")


def add_oncreate_finish(rel, super_cls):
    p = locate(rel)
    text = open(p, encoding="utf-8").read()
    if re.search(r"^\.method\s+[^\n]*\bonCreate\(Landroid/os/Bundle;\)V\s*$", text, re.M):
        raise SystemExit(f"{rel}: already defines onCreate")
    block = (
        "\n.method protected onCreate(Landroid/os/Bundle;)V\n"
        "    .locals 0\n\n"
        f"    invoke-super {{p0, p1}}, {super_cls}->onCreate(Landroid/os/Bundle;)V\n\n"
        "    invoke-virtual {p0}, Landroid/app/Activity;->finish()V\n\n"
        "    return-void\n.end method\n"
    )
    if not text.endswith("\n"):
        text += "\n"
    open(p, "w", encoding="utf-8").write(text + block)
    patched.append(f"{rel} :: +onCreate(Bundle)V super+finish")


# ---------- 1. own ad switch / ad views ----------
stub_false("com/hive/adv/model/AdvItemModel.smali", "isAdOpen", "()Z")
for v in ("AdvCardView", "AdvFloatLayout", "AdvFloatView", "AdvPauseView",
          "AdvPlayTipView", "AdvPlayView", "AdvSplashView"):
    hide_view_set_visible(f"com/hive/adv/views/{v}.smali")

# ---------- 2. aggregated splash ad (ToBid / MaxAdsManager) ----------
p = locate("o00O00o/OooOOO.smali")
text = open(p, encoding="utf-8").read()
old = (
    ".method public Oooo(Landroid/app/Activity;Landroid/view/ViewGroup;Lo00o00oo/o00000;)V\n"
    "    .locals 9\n"
)
new = (
    ".method public Oooo(Landroid/app/Activity;Landroid/view/ViewGroup;Lo00o00oo/o00000;)V\n"
    "    .locals 10\n\n"
    "    if-nez p2, :novablock_cont\n\n"
    "    const/16 v9, 0x8\n\n"
    "    invoke-virtual {p2, v9}, Landroid/view/ViewGroup;->setVisibility(I)V\n\n"
    "    :novablock_cont\n"
)
if old not in text:
    raise SystemExit("Oooo header/.locals 9 not found in o00O00o/OooOOO.smali")
open(p, "w", encoding="utf-8").write(text.replace(old, new, 1))
patched.append("o00O00o/OooOOO.smali :: Oooo hide ad container")
stub_void("o00O00o/OooOOO.smali", "OoooOoO", "(Landroid/app/Activity;)V")

# ---------- 3. in-app promo dialog ----------
stub_void("com/hive/views/o000O0Oo.smali", "OooOO0", "(Landroid/app/Activity;)V")

# ---------- 4. update pipeline ----------
stub_false("com/hive/net/resp/VersionInfoResp.smali", "isEnable", "()Z")
stub_void("o00Oo0O0/OooOOOO.smali", "OooOOOO", "(Lo00O0oO/o000;)V")
stub_void("o00Oo0O0/OooOOOO.smali", "OooOOo0", "(Lcom/hive/net/resp/VersionInfoResp;)V")
stub_void("o00Oo0O0/OooOOOO.smali", "run", "()V")
stub_void("com/hive/update/UpdateDialog.smali", "Ooooo0o",
          "(Landroid/content/Context;ILcom/hive/net/resp/VersionInfoResp;)V")
stub_void("com/hive/module/BirdUpdateDialog.smali", "Ooooo0o",
          "(Landroid/content/Context;ILcom/hive/net/resp/VersionInfoResp;)V")

# ---------- 5. pure SDK ad activities: finish on create ----------
stub_oncreate_finish("com/qq/e/ads/ADActivity.smali", "Landroid/app/Activity;")
stub_oncreate_finish("com/beizi/ad/v2/activity/BeiZiNewInterstitialActivity.smali", "Landroid/app/Activity;")
stub_oncreate_finish("com/beizi/fusion/asnp/adn/ad/widget/activity/ASNPAdActivity.smali", "Landroid/app/Activity;")
stub_oncreate_finish("com/sigmob/sdk/base/common/AdActivity.smali", "Lcom/sigmob/sdk/base/BaseAdActivity;")
stub_oncreate_finish("com/meishu/sdk/core/safe/SafeActivity.smali", "Landroid/app/Activity;")
add_oncreate_finish("com/kwad/sdk/api/proxy/app/KsFullScreenVideoActivity.smali",
                    "Lcom/kwad/sdk/api/proxy/BaseProxyActivity;")
add_oncreate_finish("com/kwad/sdk/api/proxy/app/KsFullScreenLandScapeVideoActivity.smali",
                    "Lcom/kwad/sdk/api/proxy/BaseProxyActivity;")

print("patched %d targets:" % len(patched))
for x in patched:
    print("  " + x)