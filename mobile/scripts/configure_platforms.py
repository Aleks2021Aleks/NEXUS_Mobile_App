from pathlib import Path
import plistlib
import re

ROOT = Path(__file__).resolve().parents[1]
SCHEME = "nexusmobile"
APPLICATION_ID = "com.nexus.mobile"


def patch_android() -> None:
    candidates = [
        ROOT / "android" / "app" / "build.gradle.kts",
        ROOT / "android" / "app" / "build.gradle",
    ]
    gradle = next((path for path in candidates if path.exists()), None)
    if gradle is None:
        raise SystemExit("Android app Gradle file was not generated")

    content = gradle.read_text(encoding="utf-8")
    is_kts = gradle.name.endswith(".kts")

    # flutter_appauth's AndroidX dependencies require compileSdk 34+.
    if is_kts:
        content, count = re.subn(
            r'(?m)^([ \t]*)compileSdk\s*=\s*[^\n]+',
            r'\g<1>compileSdk = 35',
            content,
            count=1,
        )
    else:
        content, count = re.subn(
            r'(?m)^([ \t]*)compileSdkVersion\s+[^\n]+',
            r'\g<1>compileSdkVersion 35',
            content,
            count=1,
        )
        if count == 0:
            content, count = re.subn(
                r'(?m)^([ \t]*)compileSdk\s*=?\s*[^\n]+',
                r'\g<1>compileSdk 35',
                content,
                count=1,
            )

    if count == 0:
        raise SystemExit(f"Could not set compileSdk to 35 in {gradle}")

    app_id_pattern = r'(?m)^(\s*)applicationId\s*(?:=\s*)?["\'][^"\']+["\']'
    if re.search(app_id_pattern, content):
        content = re.sub(
            app_id_pattern,
            lambda match: (
                match.group(1) + f'applicationId = "{APPLICATION_ID}"'
                if is_kts else
                match.group(1) + f'applicationId "{APPLICATION_ID}"'
            ),
            content,
            count=1,
        )
    else:
        needle = "    defaultConfig {\n"
        if needle not in content:
            raise SystemExit(f"Could not find defaultConfig block in {gradle}")
        insertion = (
            f'        applicationId = "{APPLICATION_ID}"\n'
            if is_kts else f'        applicationId "{APPLICATION_ID}"\n'
        )
        content = content.replace(needle, needle + insertion, 1)

    marker = 'manifestPlaceholders["appAuthRedirectScheme"]'
    if marker not in content and "appAuthRedirectScheme:" not in content:
        if is_kts:
            insertion = f'        manifestPlaceholders["appAuthRedirectScheme"] = "{SCHEME}"\n'
        else:
            insertion = f'        manifestPlaceholders = [appAuthRedirectScheme: "{SCHEME}"]\n'
        needle = "    defaultConfig {\n"
        if needle not in content:
            raise SystemExit(f"Could not find defaultConfig block in {gradle}")
        content = content.replace(needle, needle + insertion, 1)

    gradle.write_text(content, encoding="utf-8")

    # Configure each Android module as soon as its Android plugin is applied.
    # Do not use afterEvaluate: Flutter/Gradle may already have evaluated a
    # subproject by the time this root build script is configured.
    root_candidates = [
        ROOT / "android" / "build.gradle.kts",
        ROOT / "android" / "build.gradle",
    ]
    root_gradle = next((path for path in root_candidates if path.exists()), None)
    if root_gradle is None:
        raise SystemExit("Android root Gradle file was not generated")

    root_content = root_gradle.read_text(encoding="utf-8")
    marker = "// NEXUS_COMPILE_SDK_OVERRIDE"
    if marker not in root_content:
        if root_gradle.name.endswith(".kts"):
            override = (
                "\n" + marker + "\n"
                + 'subprojects {\n'
                + '    plugins.withId("com.android.application") {\n'
                + '        val androidExtension = extensions.findByName("android")\n'
                + '        if (androidExtension != null) {\n'
                + '            androidExtension.javaClass\n'
                + '                .getMethod("setCompileSdkVersion", Integer.TYPE)\n'
                + '                .invoke(androidExtension, 35)\n'
                + '        }\n'
                + '    }\n'
                + '    plugins.withId("com.android.library") {\n'
                + '        val androidExtension = extensions.findByName("android")\n'
                + '        if (androidExtension != null) {\n'
                + '            androidExtension.javaClass\n'
                + '                .getMethod("setCompileSdkVersion", Integer.TYPE)\n'
                + '                .invoke(androidExtension, 35)\n'
                + '        }\n'
                + '    }\n'
                + '}\n'
            )
        else:
            override = (
                "\n" + marker + "\n"
                + "subprojects {\n"
                + "    plugins.withId('com.android.application') {\n"
                + "        def androidExtension = extensions.findByName('android')\n"
                + "        if (androidExtension != null) {\n"
                + "            androidExtension.compileSdkVersion 35\n"
                + "        }\n"
                + "    }\n"
                + "    plugins.withId('com.android.library') {\n"
                + "        def androidExtension = extensions.findByName('android')\n"
                + "        if (androidExtension != null) {\n"
                + "            androidExtension.compileSdkVersion 35\n"
                + "        }\n"
                + "    }\n"
                + "}\n"
            )
        root_gradle.write_text(root_content + override, encoding="utf-8")


def patch_ios() -> None:
    info = ROOT / "ios" / "Runner" / "Info.plist"
    if not info.exists():
        raise SystemExit("iOS Info.plist was not generated")

    with info.open("rb") as file:
        plist = plistlib.load(file)

    url_types = plist.setdefault("CFBundleURLTypes", [])
    has_scheme = any(
        SCHEME in entry.get("CFBundleURLSchemes", [])
        for entry in url_types
    )
    if not has_scheme:
        url_types.append({
            "CFBundleURLName": f"{APPLICATION_ID}.oauth",
            "CFBundleURLSchemes": [SCHEME],
        })

    with info.open("wb") as file:
        plistlib.dump(plist, file, sort_keys=False)

    project = ROOT / "ios" / "Runner.xcodeproj" / "project.pbxproj"
    if not project.exists():
        raise SystemExit("iOS Xcode project was not generated")

    project_content = project.read_text(encoding="utf-8")
    project_content, count = re.subn(
        r'(PRODUCT_BUNDLE_IDENTIFIER\s*=\s*)[^;]+;',
        lambda match: match.group(1) + APPLICATION_ID + (
            ".RunnerTests;" if ".RunnerTests" in match.group(0) else ";"
        ),
        project_content,
    )
    if count == 0:
        raise SystemExit("Could not find PRODUCT_BUNDLE_IDENTIFIER in Xcode project")
    project.write_text(project_content, encoding="utf-8")


if __name__ == "__main__":
    patch_android()
    patch_ios()
    print(f"Configured Android application ID and iOS bundle ID: {APPLICATION_ID}")
    print(f"Configured Telegram OAuth redirect scheme: {SCHEME}://oauth/callback")
