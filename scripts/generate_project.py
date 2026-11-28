#!/usr/bin/env python3
"""Generate a dependency-free Xcode project with stable identifiers."""
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'ios'


def identifier(name):
    return hashlib.sha1(name.encode()).hexdigest()[:24].upper()


def quote(value):
    return '"' + str(value).replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n') + '"'


def generate():
    objects = []

    def obj(name, body):
        key = identifier(name)
        objects.append(f'\t\t{key} = {{ {body} }};')
        return key

    sources = []
    source_refs = []
    for source in sorted((IOS / 'Sources').glob('*.swift')):
        ref = obj('ref:' + source.name,
                  f'isa = PBXFileReference; lastKnownFileType = sourcecode.swift; path = {quote(source.name)}; sourceTree = "<group>";')
        source_refs.append(ref)
        sources.append(obj('build:' + source.name, f'isa = PBXBuildFile; fileRef = {ref};'))
    sources_group = obj('sources', f'isa = PBXGroup; path = Sources; sourceTree = "<group>"; children = ({",".join(source_refs)});')
    resource_refs, resource_builds = [], []
    for path, kind in [('Game', 'folder'), ('Web/native-bridge.js', 'sourcecode.javascript'),
                       ('Assets.xcassets', 'folder.assetcatalog')]:
        ref = obj('ref:' + path,
                  f'isa = PBXFileReference; lastKnownFileType = {kind}; path = {quote(path)}; sourceTree = "<group>";')
        resource_refs.append(ref)
        resource_builds.append(obj('build:' + path, f'isa = PBXBuildFile; fileRef = {ref};'))
    product = obj('product', 'isa = PBXFileReference; explicitFileType = wrapper.application; includeInIndex = 0; path = LivingWithSister.app; sourceTree = BUILT_PRODUCTS_DIR;')
    products = obj('products', f'isa = PBXGroup; name = Products; sourceTree = "<group>"; children = ({product});')
    main = obj('main', f'isa = PBXGroup; sourceTree = "<group>"; children = ({sources_group},{",".join(resource_refs)},{products});')
    source_phase = obj('source-phase', f'isa = PBXSourcesBuildPhase; buildActionMask = 2147483647; files = ({",".join(sources)}); runOnlyForDeploymentPostprocessing = 0;')
    resource_phase = obj('resource-phase', f'isa = PBXResourcesBuildPhase; buildActionMask = 2147483647; files = ({",".join(resource_builds)}); runOnlyForDeploymentPostprocessing = 0;')
    frameworks = obj('frameworks', 'isa = PBXFrameworksBuildPhase; buildActionMask = 2147483647; files = (); runOnlyForDeploymentPostprocessing = 0;')
    preflight = obj('preflight', 'isa = PBXShellScriptBuildPhase; buildActionMask = 2147483647; files = (); inputPaths = (); outputPaths = (); name = "Validate Game Resources"; runOnlyForDeploymentPostprocessing = 0; alwaysOutOfDate = 1; shellPath = /bin/sh; shellScript = ' + quote('set -eu\npython3 "$SRCROOT/../scripts/prepare_game.py" --check\n') + ';')
    project_configs, target_configs = [], []
    for name in ['Debug', 'Release']:
        settings = {
            'CLANG_ENABLE_MODULES': 'YES', 'CLANG_ENABLE_OBJC_ARC': 'YES',
            'IPHONEOS_DEPLOYMENT_TARGET': '15.0', 'SDKROOT': 'iphoneos',
            'SWIFT_VERSION': '5.0', 'ENABLE_USER_SCRIPT_SANDBOXING': 'NO',
            'DEBUG_INFORMATION_FORMAT': 'dwarf' if name == 'Debug' else 'dwarf-with-dsym',
            'SWIFT_OPTIMIZATION_LEVEL': '-Onone' if name == 'Debug' else '-O',
            'SWIFT_COMPILATION_MODE': 'singlefile' if name == 'Debug' else 'wholemodule',
        }
        if name == 'Debug':
            settings['SWIFT_ACTIVE_COMPILATION_CONDITIONS'] = 'DEBUG'
        body = ' '.join(f'{k} = {quote(v)};' for k, v in settings.items())
        project_configs.append(obj('project:' + name, f'isa = XCBuildConfiguration; name = {name}; buildSettings = {{ {body} }};'))
        settings = {
            'PRODUCT_NAME': 'LivingWithSister', 'PRODUCT_BUNDLE_IDENTIFIER': 'org.local.livingwithsister',
            'INFOPLIST_FILE': 'Info.plist', 'GENERATE_INFOPLIST_FILE': 'NO',
            'TARGETED_DEVICE_FAMILY': '1,2', 'CODE_SIGN_STYLE': 'Automatic',
            'ASSETCATALOG_COMPILER_APPICON_NAME': 'AppIcon',
            'SUPPORTED_PLATFORMS': 'iphoneos iphonesimulator',
            'SUPPORTS_MACCATALYST': 'NO', 'SUPPORTS_MAC_DESIGNED_FOR_IPHONE_IPAD': 'NO',
            'LD_RUNPATH_SEARCH_PATHS': '$(inherited) @executable_path/Frameworks',
        }
        body = ' '.join(f'{k} = {quote(v)};' for k, v in settings.items())
        target_configs.append(obj('target:' + name, f'isa = XCBuildConfiguration; name = {name}; buildSettings = {{ {body} }};'))
    pc = obj('project-configs', f'isa = XCConfigurationList; buildConfigurations = ({",".join(project_configs)}); defaultConfigurationIsVisible = 0; defaultConfigurationName = Release;')
    tc = obj('target-configs', f'isa = XCConfigurationList; buildConfigurations = ({",".join(target_configs)}); defaultConfigurationIsVisible = 0; defaultConfigurationName = Release;')
    target = obj('target', f'isa = PBXNativeTarget; buildConfigurationList = {tc}; buildPhases = ({preflight},{source_phase},{frameworks},{resource_phase}); buildRules = (); dependencies = (); name = LivingWithSister; productName = LivingWithSister; productReference = {product}; productType = "com.apple.product-type.application";')
    project = obj('project', f'isa = PBXProject; attributes = {{ LastUpgradeCheck = 1600; TargetAttributes = {{ {target} = {{ CreatedOnToolsVersion = 16.0; }}; }}; }}; buildConfigurationList = {pc}; compatibilityVersion = "Xcode 14.0"; developmentRegion = "zh-Hans"; hasScannedForEncodings = 0; knownRegions = ("zh-Hans",en,Base); mainGroup = {main}; productRefGroup = {products}; projectDirPath = ""; projectRoot = ""; targets = ({target});')
    path = IOS / 'LivingWithSister.xcodeproj'
    path.mkdir(exist_ok=True)
    (path / 'project.pbxproj').write_text('// !$*UTF8*$!\n{\n\tarchiveVersion = 1;\n\tclasses = {};\n\tobjectVersion = 56;\n\tobjects = {\n' + '\n'.join(objects) + f'\n\t}};\n\trootObject = {project};\n}}\n')
    schemes = path / 'xcshareddata/xcschemes'
    schemes.mkdir(parents=True, exist_ok=True)
    entry = f'<BuildableReference BuildableIdentifier="primary" BlueprintIdentifier="{target}" BuildableName="LivingWithSister.app" BlueprintName="LivingWithSister" ReferencedContainer="container:LivingWithSister.xcodeproj"/>'
    (schemes / 'LivingWithSister.xcscheme').write_text(f'''<?xml version="1.0" encoding="UTF-8"?>
<Scheme LastUpgradeVersion="1600" version="1.3">
  <BuildAction parallelizeBuildables="YES" buildImplicitDependencies="YES"><BuildActionEntries><BuildActionEntry buildForTesting="YES" buildForRunning="YES" buildForProfiling="YES" buildForArchiving="YES" buildForAnalyzing="YES">{entry}</BuildActionEntry></BuildActionEntries></BuildAction>
  <TestAction buildConfiguration="Debug" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.IDEFoundation.Launcher.LLDB" shouldUseLaunchSchemeArgsEnv="YES"/>
  <LaunchAction buildConfiguration="Debug" selectedDebuggerIdentifier="Xcode.DebuggerFoundation.Debugger.LLDB" selectedLauncherIdentifier="Xcode.IDEFoundation.Launcher.LLDB" launchStyle="0" useCustomWorkingDirectory="NO" ignoresPersistentStateOnLaunch="NO" debugDocumentVersioning="YES" debugServiceExtension="internal" allowLocationSimulation="YES"><BuildableProductRunnable runnableDebuggingMode="0">{entry}</BuildableProductRunnable></LaunchAction>
  <ProfileAction buildConfiguration="Release" shouldUseLaunchSchemeArgsEnv="YES" savedToolIdentifier="" useCustomWorkingDirectory="NO" debugDocumentVersioning="YES"><BuildableProductRunnable runnableDebuggingMode="0">{entry}</BuildableProductRunnable></ProfileAction>
  <AnalyzeAction buildConfiguration="Debug"/>
  <ArchiveAction buildConfiguration="Release" revealArchiveInOrganizer="YES"/>
</Scheme>
''')
    print(path)


if __name__ == '__main__':
    generate()
