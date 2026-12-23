# JuzhiClean（橘汁 3.0.8.0 去广告独立版）

把原版 `base/juzhi-3.0.8.0-base.apk` 用 apktool 反编译 → `scripts/patch_smali.py` 打 smali 补丁 → 回编 → zipalign → apksigner 签名，
输出免 root、免 LSPosed 的独立去广告 APK `dist/JuzhiClean-3.0.8.0.apk`。

## 改动点（24 处 smali）

- `com.hive.adv.model.AdvItemModel.isAdOpen()` 恒 false（信息流广告开关）
- `com.hive.adv.views.*` 的 7 个广告 View `setVisible(Z)` 强制 `View.GONE`
- `o00O00o.OooOOO.Oooo(Activity,ViewGroup,Callback)` 入口隐藏广告容器；`OoooOoO(Activity)` 直接 return（插屏预热）
- `com.hive.views.o000O0Oo.OooOO0(Activity)` 直接 return（推广弹窗）
- `VersionInfoResp.isEnable()` 恒 false；`o00Oo0O0.OooOOOO.{OooOOOO,OooOOo0,run}`、`UpdateDialog`/`BirdUpdateDialog.Ooooo0o` 直接 return
- 广告 SDK Activity（qq、beizi、sigmob、meishu、kwad 全屏视频）`onCreate` 后立刻 `finish()`（保留激励视频）

## GitHub Actions

push 到 `main` 或手动 Run workflow → Artifact `JuzhiClean-APK` 即产物。密钥 `keys/juzhi-clean.jks`（store/key 密码 `juzhiclean123`，alias `juzhiclean`）。

本地构建：`bash scripts/build.sh`（需 JDK 17、Android SDK build-tools、python3、apktool 2.9.3 jar 自动下载）。
