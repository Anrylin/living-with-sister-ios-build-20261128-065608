# 妹相随 · iOS 移植工程

这是基于上游 `Archi` 分支的 RPG Maker MV 移植工程，默认使用黑白贴图，面向 iPhone / iPad，最低 iOS 15。下载与安装入口见本仓库 `README.md`；原始汉化说明见上游仓库。

平台适配源码、完整资源、自动测试，以及 macOS 下的模拟器和真机 Release 编译均已通过。已生成 **未签名 IPA**，安装前需要重新签名。尚未完成 iOS 上的实际游玩、音频与触控验证，应作为移植测试版使用。

本次成功构建：https://github.com/Anrylin/living-with-sister-ios-build-20261128-065608/actions/runs/46119002781

## 在 Mac 上构建

需要 Xcode 16 或更新版本、Python 3.9+。工程没有 CocoaPods、SPM 或 XcodeGen 依赖。

如果使用本次提供的完整工程包，`ios/Game` 已含运行资源，可直接打开：

```sh
open ios/LivingWithSister.xcodeproj
```

选择 `LivingWithSister` scheme 和模拟器，点击 Run。连接真机时，在 Signing & Capabilities 选择自己的 Team，并将 Bundle Identifier 改为自己的唯一标识，再运行。

从本仓库检出后，先获取固定上游源码，再导入资源：

```sh
python3 scripts/fetch_upstream.py
python3 scripts/prepare_game.py --download
```

该命令下载上游 2026.8.30 黑白版 APK，验证 SHA-256，仅提取运行资源，再叠加本地 `js`、`data` 和 `img (黑白版贴图)`。生成资源不提交 Git。使用稀疏检出时，须先包含这三个目录。

也可以提供已有的同版黑白 APK：

```sh
python3 scripts/prepare_game.py --apk /path/to/NoColored.apk
python3 scripts/prepare_game.py --check
```

导入工具会生成 iOS 启动页，关闭 Android 启动插件，追加 iOS 适配插件，并将字体集合中的首个字形面导出为独立 TTF，以便作为 WebKit 网页字体加载。不会执行 APK 中的 Android 代码。

## 构建产物

```sh
# 模拟器 .app
bash scripts/build_ios.sh --simulator

# 真机 arm64 .app 和未签名 IPA
bash scripts/build_ios.sh
```

未签名产物位于 `build/LivingWithSister-unsigned.ipa`。它需要通过自有证书或侧载工具重新签名后才能安装。通过 Xcode 的 Product → Archive 可走自己的签名导出流程。

`.github/workflows/ios.yml` 提供 GitHub Actions 的 macOS 构建流程。在自己的 GitHub 仓库启用 Actions 后，可手动运行 `iOS build`，下载 `LivingWithSister-unsigned-ipa` artifact。本次已执行并通过该流程。

## 已实现的适配

- WKWebView 运行现有 MV 引擎；横屏、刘海和安全区适配，保留触摸与上游虚拟按键。
- 仅监听 `127.0.0.1` 的原生资源服务，支持 fetch、Blob Worker、正确的资源 MIME 和音频字节范围请求。上游 AudioStreaming / stbvorbis 在浏览器中解码 Ogg。
- WKUIDelegate 同步桥兼容上游 `ExternalStorageSaveManager`，存档按原有 LZString Base64 格式原子写入。原生写入失败会向游戏报告失败。
- 应用进入后台时暂停游戏与音频，回到前台恢复。游戏网页进程被系统回收后重新加载；未保存进度无法恢复。
- 导航限制在本机游戏来源，原生存档接口只接受固定存档文件名。

## 存档迁移

iOS 存档目录为：“文件”App → 浏览 → 我的 iPhone / iPad → 妹相随 → `Saves`。也可以用 Finder 的文件共享访问。

迁移安卓版存档时，先把安卓版 `Android/data/jp.hbox.ImoutoFantasy.DLC/files/save/` 中的文件导出。彻底关闭 iOS 游戏，将 `global.rpgsave`、`file*.rpgsave`、`common.rpgsave` 等复制到 iOS 的 `Saves`，然后重新打开游戏。导入前备份原存档；不要只复制槽位文件而漏掉 `global.rpgsave`。不同游戏内容版本的存档兼容性仍需实测。

游戏的第一个存档槽为自动存档，手动保存请使用后续槽位。保持 Bundle Identifier 和签名身份一致进行覆盖更新；卸载应用会删除本地数据。

## 验证

```sh
python3 -m unittest discover -s tests -p 'test_*.py' -v
node --test tests/bridge.test.cjs
mkdir -p build
swiftc -swift-version 5 ios/Sources/SaveStore.swift ios/Sources/HTTPFileResponse.swift \
    tests/NativeTests.swift -o build/native-tests
build/native-tests
python3 scripts/prepare_game.py --check
```

已在 Linux 验证：资源导入与字体转换、真实上游存档插件和桥接协议、重启后读取、备份恢复、旧 WebStorage 迁移、写入失败传播、原生文件读写与 HTTP 范围处理。Swift 源码已在 macOS runner 中使用 Apple SDK 完成模拟器和真机编译及链接。

iOS 交互验收仍需要确认：启动标题和实际游玩、中文字体、Ogg 音效与背景音乐、双指返回和虚拟按钮、存读档及强制退出后重开、切后台和锁屏后的音频恢复。自动流程会构建模拟器与真机包，但不能替代这些交互测试。

## 来源

上游仓库：https://github.com/ArchiDreamZ/Living_With_Sister-Monochrome_Fantasy-Android-Chinese_Localization

本次基础提交：`8750d1042056f1750aeccdffc2865019dfec0b46`。

补齐资源的 APK：上游 Release `2026.8.30` / `NoColored-Imouto_Life_Fantasy-v1.2.8-ArchiDreamZ-v2026.8.30.apk`。

SHA-256：`3d8162ad8820a832bb4ac4a18e7d6c6aa7585aab3d2f936f5a6e71ebf9466c9e`。

游戏、汉化、引擎和第三方插件的权利及原有声明归各自作者所有；平台适配不改变这些声明。
