from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHEME = "nexusmobile"


def patch_android() -> None:
    candidates = [
        ROOT / "android" / "app" / "build.gradle.kts",
        ROOT / "android" / "app" / "build.gradle",
    ]
    gradle = next((path for path in candidates if path.exists()), None)
    if gradle is None:
        raise SystemExit("Android app Gradle file was not generated")

    content = gradle.read_text(encoding="utf-8")
    marker = 'manifestPlaceholders["appAuthRedirectScheme"]'
    if marker in content:
        return

    if gradle.name.endswith(".kts"):
        insertion = f'        manifestPlaceholders["appAuthRedirectScheme"] = "{SCHEME}"\n'
    else:
        insertion = f'        manifestPlaceholders = [appAuthRedirectScheme: "{SCHEME}"]\n'
    needle = "    defaultConfig {\n"
    if needle not in content:
        raise SystemExit(f"Could not find defaultConfig block in {gradle}")
    content = content.replace(needle, needle + insertion, 1)
    gradle.write_text(content, encoding="utf-8")


def patch_ios() -> None:
    info = ROOT / "ios" / "Runner" / "Info.plist"
    if not info.exists():
        raise SystemExit("iOS Info.plist was not generated")
    content = info.read_text(encoding="utf-8")
    if "<string>nexusmobile</string>" in content:
        return
    block = """\t<key>CFBundleURLTypes</key>
\t<array>
\t\t<dict>
\t\t\t<key>CFBundleURLSchemes</key>
\t\t\t<array>
\t\t\t\t<string>nexusmobile</string>
\t\t\t</array>
\t\t</dict>
\t</array>
"""
    if "</dict>" not in content:
        raise SystemExit("Could not find root dictionary in Info.plist")
    content = content.replace("</dict>", block + "</dict>", 1)
    info.write_text(content, encoding="utf-8")


if __name__ == "__main__":
    patch_android()
    patch_ios()
    print("Configured Telegram OAuth redirect scheme: nexusmobile://oauth/callback")
