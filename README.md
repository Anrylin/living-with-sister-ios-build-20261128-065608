# 妹相随 · iOS 移植测试版

将 [ArchiDreamZ 的 Android 中文精翻项目](https://github.com/ArchiDreamZ/Living_With_Sister-Monochrome_Fantasy-Android-Chinese_Localization) 的 RPG Maker MV 版本适配到 iPhone / iPad。当前提供 **黑白版、iOS 15.0+、ARM64、未签名 IPA**。

这是社区移植测试工程，与原游戏作者、发行商及上游汉化作者没有官方隶属关系。游戏、汉化与第三方插件的原有权利和声明归各自作者所有。

## 下载 IPA

**[点击直接下载 LivingWithSister-unsigned.ipa（约 236 MiB）](https://github.com/Anrylin/living-with-sister-ios-build-20261128-065608/releases/download/v0.1.0/LivingWithSister-unsigned.ipa)**

也可以进入 **[Releases 下载页面](https://github.com/Anrylin/living-with-sister-ios-build-20261128-065608/releases/tag/v0.1.0)**，在 Assets 中选择 `.ipa`。公开 Release 附件可直接下载，无需进入 Actions。Actions 的构建产物有保留期限，日常下载请使用 Releases。

SHA-256：

```text
9377b981b88d22c82637d79e7dc58e2251122a3e8c2e556f4ea3aa4fe0cbd4a3
```

## 安装方式

1. 下载 `.ipa` 到电脑或侧载工具支持的位置。
2. 使用 AltStore、SideStore 或自己的 iOS 签名工具为 IPA 签名并安装；也可以按照下方说明使用 Xcode 自行构建。
3. 在 iPhone / iPad 上按签名工具提示完成必要的信任或开发者设置，再打开游戏。

**该 IPA 没有签名，无法仅通过 Safari 点击后直接安装。** 签名有效期和续签方式由所使用的证书、Apple 账号与工具决定。

## 当前完成情况

- WKWebView 原生容器，横屏、安全区适配，保留上游触控和虚拟按钮。
- 本机资源服务及 Ogg 音频解码插件集成。
- 原生存档桥接，沿用 LZString Base64 存档格式，包含公共存档和备份功能。
- 后台暂停与前台恢复。
- GitHub Actions 自动获取固定上游资源、运行测试、构建模拟器及真机版本。

**已验证：** [macOS 构建成功记录](https://github.com/Anrylin/living-with-sister-ios-build-20261128-065608/actions/runs/46119002781)、模拟器与真机编译、6 项资源测试、5 项存档桥兼容测试、35 项原生存档和 HTTP 检查，以及 IPA 的 ARM64 / iPhoneOS 标识和资源完整性。详情见 [构建校验记录](docs/ipa-validation.json)。

**尚未验证：** iOS 实际游玩、触控、声音和长时间运行。编译成功不代表已完成真机体验验收；遇到问题请提交 [Issue](https://github.com/Anrylin/living-with-sister-ios-build-20261128-065608/issues)，说明设备型号、iOS 版本、签名方式、复现步骤及报错内容。

## 操作与存档

- 点击屏幕：确认 / 对话；双指点击：返回；长按：消息快进。
- 上游虚拟按钮默认大多隐藏，通过控制按钮开启。
- 存档目录：“文件”App → 浏览 → 我的 iPhone / iPad → 妹相随 → `Saves`。
- 第一个存档槽用于自动存档，手动存档请使用后续槽位。
- 迁移 Android 存档时，彻底关闭游戏后复制 `global.rpgsave`、`file*.rpgsave`、`common.rpgsave` 等到 `Saves`，重开游戏。先备份原文件，不同内容版本的兼容性需要实测。
- 卸载 App 会删除其本地数据，请提前导出存档。

## 自行构建

本仓库保存平台适配源码和构建脚本，游戏源码及资源在构建时从固定上游版本获取。

### GitHub Actions

Fork 仓库，在 Actions 中启用工作流，选择 **iOS build → Run workflow**。完成后在该运行的 Artifacts 下载 `LivingWithSister-unsigned-ipa`，解压即可获得未签名 IPA。

### Mac / Xcode

需要 Xcode 16+、Python 3.9+、Git；运行测试还需要 Node.js。

```sh
git clone https://github.com/Anrylin/living-with-sister-ios-build-20261128-065608.git
cd living-with-sister-ios-build-20261128-065608
python3 scripts/fetch_upstream.py
python3 scripts/prepare_game.py --download
open ios/LivingWithSister.xcodeproj
```

在 Xcode 中选择自己的 Signing Team 和唯一 Bundle Identifier，可连接设备构建；如需未签名 IPA：

```sh
bash scripts/build_ios.sh
# 输出：build/LivingWithSister-unsigned.ipa
```

详细适配、测试和存档说明见 [README.iOS.md](README.iOS.md)。

## 版本来源

- 上游源码提交：`8750d1042056f1750aeccdffc2865019dfec0b46`（`Archi` 分支）。
- 运行资源：上游 `2026.8.30` Release 中的黑白 APK，脚本校验 SHA-256 后导入。
- v0.1.0 IPA 对应本仓库构建提交：`835392000db1a5138ddc4d8ad409eeef3e4b0746`。
- 保留原有游戏、汉化、引擎及插件声明；本仓库的公开不改变这些内容的授权。
