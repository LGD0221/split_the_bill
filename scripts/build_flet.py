from __future__ import annotations

import argparse
import os
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlparse


APP_DIR = "scripts"
MODULE_NAME = "flet_app"
PROJECT_NAME = "split_the_bill"
PRODUCT_NAME = "Split The Bill"
ORG_NAME = "com.splitbill"
ANDROID_REQUIRED_PACKAGES = [
    ("platform-tools", Path("platform-tools")),
    ("platforms;android-35", Path("platforms") / "android-35"),
    ("build-tools;34.0.0", Path("build-tools") / "34.0.0"),
]
STORAGE_ROOT_CONFIG = ".split_the_bill_build_root"


def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent


def storage_root_config_path(root: Path) -> Path:
    return root / STORAGE_ROOT_CONFIG


def read_storage_root_config(root: Path) -> Path | None:
    config_path = storage_root_config_path(root)
    if not config_path.exists():
        return None
    value = config_path.read_text(encoding="utf-8").strip()
    if not value:
        return None
    return Path(value)


def resolve_storage_root(root: Path, override: Path | None = None) -> Path:
    candidate = override
    if candidate is None:
        env_override = os.environ.get("SPLIT_THE_BILL_BUILD_ROOT")
        if env_override:
            candidate = Path(env_override)
    if candidate is None:
        candidate = read_storage_root_config(root)
    if candidate is None:
        return root
    candidate = candidate.expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    return candidate.resolve()


def build_home(root: Path, storage_root: Path | None = None) -> Path:
    base = storage_root or resolve_storage_root(root)
    return base / ".flet_build_home"


def build_tmp(root: Path, storage_root: Path | None = None) -> Path:
    base = storage_root or resolve_storage_root(root)
    return base / ".flet_tmp"


def default_output_dir(root: Path, target: str) -> Path:
    return root / "release" / f"flet_{target}"


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def symlink_support_error(work_dir: Path) -> str | None:
    ensure_dir(work_dir)
    target = work_dir / "symlink-target.txt"
    link = work_dir / "symlink-link.txt"
    target.write_text("split_the_bill", encoding="ascii")
    try:
        try:
            if link.exists() or link.is_symlink():
                link.unlink()
        except OSError:
            pass
        os.symlink(target, link)
        return None
    except OSError as exc:
        return str(exc)
    finally:
        for path in (link, target):
            try:
                if path.exists() or path.is_symlink():
                    path.unlink()
            except OSError:
                pass


def configure_build_env(root: Path, storage_root: Path | None = None) -> dict[str, str]:
    base = storage_root or resolve_storage_root(root)
    home_dir = ensure_dir(build_home(root, base))
    tmp_dir = ensure_dir(build_tmp(root, base))
    pub_cache = ensure_dir(home_dir / "Pub" / "Cache")
    gradle_user_home = ensure_dir(home_dir / ".gradle")
    env = os.environ.copy()
    env["HOME"] = str(home_dir)
    env["TEMP"] = str(tmp_dir)
    env["TMP"] = str(tmp_dir)
    env["TMPDIR"] = str(tmp_dir)
    env["PUB_CACHE"] = str(pub_cache)
    env["GRADLE_USER_HOME"] = str(gradle_user_home)
    if platform.system() == "Windows":
        local_app_data = ensure_dir(home_dir / "AppData" / "Local")
        env["USERPROFILE"] = str(home_dir)
        env["LOCALAPPDATA"] = str(local_app_data)
    android_home = home_dir / "Android" / "sdk"
    if android_home.exists():
        env["ANDROID_HOME"] = str(android_home)
        env["ANDROID_SDK_ROOT"] = str(android_home)
    java_root = home_dir / "java"
    if java_root.exists():
        installed_jdks = sorted(path for path in java_root.iterdir() if path.is_dir())
        if installed_jdks:
            env["JAVA_HOME"] = str(installed_jdks[-1])
    apply_proxy_settings(env)
    return env


def local_android_home(root: Path, storage_root: Path | None = None) -> Path:
    return build_home(root, storage_root) / "Android" / "sdk"


def sdkmanager_path(android_home: Path) -> Path | None:
    for candidate in (
        android_home / "cmdline-tools" / "latest" / "bin" / "sdkmanager.bat",
        android_home / "cmdline-tools" / "12.0" / "bin" / "sdkmanager.bat",
    ):
        if candidate.exists():
            return candidate
    return None


def ensure_android_sdk_packages(
    root: Path,
    env: dict[str, str],
    storage_root: Path | None = None,
) -> None:
    android_home = local_android_home(root, storage_root)
    java_home = env.get("JAVA_HOME")
    if not android_home.exists() or not java_home:
        return

    versioned_tools = android_home / "cmdline-tools" / "12.0"
    latest_tools = android_home / "cmdline-tools" / "latest"
    if not latest_tools.exists() and versioned_tools.exists():
        shutil.copytree(versioned_tools, latest_tools)

    sdkmanager = sdkmanager_path(android_home)
    if not sdkmanager:
        return

    sdk_env = {
        **env,
        "ANDROID_HOME": str(android_home),
        "ANDROID_SDK_ROOT": str(android_home),
        "JAVA_HOME": java_home,
    }

    missing_packages = [
        package
        for package, relative_dir in ANDROID_REQUIRED_PACKAGES
        if not (android_home / relative_dir).exists()
    ]

    if not missing_packages and (android_home / "licenses").exists():
        return

    for package in missing_packages:
        run_with_retries(
            [str(sdkmanager), package],
            cwd=root,
            env=sdk_env,
            input="y\n" * 32,
        )

    if not (android_home / "licenses").exists():
        run_with_retries(
            [str(sdkmanager), "--licenses"],
            cwd=root,
            env=sdk_env,
            input="y\n" * 64,
        )


def run_with_retries(
    args: list[str],
    cwd: Path,
    env: dict[str, str],
    input: str,
    attempts: int = 3,
) -> None:
    last_result: subprocess.CompletedProcess[str] | None = None
    for attempt in range(1, attempts + 1):
        result = subprocess.run(
            args,
            cwd=cwd,
            env=env,
            input=input,
            text=True,
            capture_output=True,
        )
        if result.returncode == 0:
            if result.stdout:
                print(result.stdout, end="")
            return
        last_result = result
        if attempt < attempts:
            print(
                f"Command failed (attempt {attempt}/{attempts}): {' '.join(args)}",
                file=sys.stderr,
            )
            if result.stderr:
                print(result.stderr, file=sys.stderr)
            time.sleep(5 * attempt)
    assert last_result is not None
    if last_result.stdout:
        print(last_result.stdout, end="", file=sys.stderr)
    if last_result.stderr:
        print(last_result.stderr, file=sys.stderr)
    raise subprocess.CalledProcessError(
        last_result.returncode,
        last_result.args,
        output=last_result.stdout,
        stderr=last_result.stderr,
    )


def apply_proxy_settings(env: dict[str, str]) -> None:
    proxy_url = (
        env.get("HTTPS_PROXY")
        or env.get("HTTP_PROXY")
        or env.get("https_proxy")
        or env.get("http_proxy")
    )
    if not proxy_url:
        return

    env.setdefault("HTTP_PROXY", proxy_url)
    env.setdefault("HTTPS_PROXY", proxy_url)
    env.setdefault("http_proxy", proxy_url)
    env.setdefault("https_proxy", proxy_url)
    env.setdefault("ALL_PROXY", proxy_url)

    parsed = urlparse(proxy_url)
    if not parsed.hostname or not parsed.port:
        return

    java_flags = [
        f"-Dhttp.proxyHost={parsed.hostname}",
        f"-Dhttp.proxyPort={parsed.port}",
        f"-Dhttps.proxyHost={parsed.hostname}",
        f"-Dhttps.proxyPort={parsed.port}",
        "-Djava.net.useSystemProxies=true",
    ]

    if parsed.username:
        java_flags.append(f"-Dhttp.proxyUser={unquote(parsed.username)}")
        java_flags.append(f"-Dhttps.proxyUser={unquote(parsed.username)}")
    if parsed.password:
        java_flags.append(f"-Dhttp.proxyPassword={unquote(parsed.password)}")
        java_flags.append(f"-Dhttps.proxyPassword={unquote(parsed.password)}")

    if platform.system() == "Windows":
        java_flags.extend(
            [
                "-Djavax.net.ssl.trustStoreType=Windows-ROOT",
                "-Dhttps.protocols=TLSv1.3,TLSv1.2",
                "-Djdk.tls.client.protocols=TLSv1.3,TLSv1.2",
            ]
        )

    append_env_flags(env, "JAVA_TOOL_OPTIONS", java_flags)
    append_env_flags(env, "GRADLE_OPTS", java_flags)


def append_env_flags(env: dict[str, str], key: str, flags: list[str]) -> None:
    existing = env.get(key, "").strip()
    combined = existing.split() if existing else []
    for flag in flags:
        if flag not in combined:
            combined.append(flag)
    env[key] = " ".join(combined)


def validate_host(
    target: str,
    root: Path,
    storage_root: Path | None = None,
) -> int | None:
    system = platform.system()
    if target == "ipa" and system != "Darwin":
        print("iOS IPA builds must run on macOS with Xcode and Apple signing.", file=sys.stderr)
        return 2
    if system == "Windows":
        error = symlink_support_error(build_tmp(root, storage_root))
        if error:
            print(
                "Windows Flutter plugin builds require symlink support.\n"
                "Enable Windows Developer Mode, then rerun:\n"
                "  start ms-settings:developers\n"
                f"Symlink test failed with: {error}",
                file=sys.stderr,
            )
            return 2
    return None


def build_command(
    target: str,
    output_dir: Path,
    skip_flutter_doctor: bool,
    build_version: str | None = None,
    build_number: str | None = None,
) -> list[str]:
    command = [
        sys.executable,
        "-m",
        "flet_cli.cli",
        "build",
        target,
        APP_DIR,
        "--module-name",
        MODULE_NAME,
        "--project",
        PROJECT_NAME,
        "--product",
        PRODUCT_NAME,
        "--org",
        ORG_NAME,
        "-o",
        str(output_dir),
        "--yes",
        "--no-rich-output",
    ]
    if skip_flutter_doctor:
        command.append("--skip-flutter-doctor")
    if build_version:
        command.extend(["--build-version", build_version])
    if build_number:
        command.extend(["--build-number", build_number])
    return command


def archive_windows_build(root: Path, output_dir: Path) -> Path:
    release_dir = root / "release"
    archive_base = release_dir / "split_the_bill_flet_windows_x64"
    archive_path = archive_base.with_suffix(".zip")
    staging_dir = archive_base
    if archive_path.exists():
        archive_path.unlink()
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    shutil.copytree(output_dir, staging_dir)
    try:
        shutil.make_archive(
            base_name=str(archive_base),
            format="zip",
            root_dir=release_dir,
            base_dir=staging_dir.name,
        )
    finally:
        if staging_dir.exists():
            shutil.rmtree(staging_dir)
    return archive_path


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build split_the_bill Flet apps with project-local caches."
    )
    parser.add_argument("target", choices=["windows", "apk", "ipa"])
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="Override the Flet build output directory.",
    )
    parser.add_argument(
        "--run-flutter-doctor",
        action="store_true",
        help="Run Flutter doctor during the build.",
    )
    parser.add_argument(
        "--build-root",
        type=Path,
        help=(
            "Override the root directory used for .flet_build_home and .flet_tmp. "
            "Can also be set with SPLIT_THE_BILL_BUILD_ROOT."
        ),
    )
    parser.add_argument(
        "--build-version",
        help="Override the app version shown to users, e.g. 1.0.0.",
    )
    parser.add_argument(
        "--build-number",
        help="Override the internal build number, e.g. 1.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    root = repo_root()
    storage_root = resolve_storage_root(root, args.build_root)
    output_dir = args.output_dir or default_output_dir(root, args.target)

    host_status = validate_host(args.target, root, storage_root)
    if host_status is not None:
        return host_status

    env = configure_build_env(root, storage_root)
    if args.target == "apk":
        ensure_android_sdk_packages(root, env, storage_root)
    ensure_dir(output_dir.parent)
    print(f"Repo root: {root}")
    print(f"Build target: {args.target}")
    print(f"Output dir: {output_dir}")
    print(f"Build storage root: {storage_root}")
    print(f"Build home: {env['HOME']}")
    print(f"Gradle home: {env['GRADLE_USER_HOME']}")
    print(f"Temp dir: {env['TEMP']}")

    command = build_command(
        target=args.target,
        output_dir=output_dir,
        skip_flutter_doctor=not args.run_flutter_doctor,
        build_version=args.build_version,
        build_number=args.build_number,
    )
    completed = subprocess.run(command, cwd=root, env=env)
    if completed.returncode == 0 and args.target == "windows":
        archive_path = archive_windows_build(root, output_dir)
        print(f"Windows archive: {archive_path}")
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())
