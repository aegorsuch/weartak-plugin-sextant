"""Publish a separately signed Dev APK only when its version advances."""

import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


REPO = "aegorsuch/weartak-plugin-sextant"
PACKAGE = "com.weartak.plugin.sextant.dev"
SIGNER = "a3ed63aa088d53fcd0b5e3f2dabeda4cf06775bbaa0b5d29e4d4a286a16d4830"
ROOT = Path(__file__).resolve().parent.parent


class PublishError(Exception):
    pass


def command(*args, cwd=ROOT):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True)
    if result.returncode:
        raise PublishError(f"Command failed: {args[0]} (exit {result.returncode}): {result.stderr.strip()}")
    return result.stdout.strip()


def apk_info(apk, aapt, apksigner):
    badging = command(str(aapt), "dump", "badging", str(apk))
    match = re.search(
        r"^package: name='([^']+)' versionCode='([0-9]+)' versionName='([^']+)'",
        badging,
        re.MULTILINE,
    )
    if not match or match[1] != PACKAGE or not match[3].endswith("-dev"):
        raise PublishError(f"Invalid Dev package or version in {apk.name}.")
    signature = command(str(apksigner), "verify", "--print-certs", str(apk))
    certificates = re.findall(r"^Signer #[0-9]+ certificate SHA-256 digest: ([0-9a-fA-F]+)$", signature, re.MULTILINE)
    if len(certificates) != 1 or certificates[0].lower() != SIGNER:
        raise PublishError(f"Invalid Dev signer in {apk.name}.")
    return int(match[2]), match[3]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def releases():
    pages = json.loads(command("gh", "api", "--paginate", "--slurp",
                               f"repos/{REPO}/releases?per_page=100"))
    return [release for page in pages for release in page]


def published_codes(existing, aapt, apksigner):
    codes = []
    with tempfile.TemporaryDirectory(prefix="sextant-dev-guard-") as directory:
        for release in existing:
            if not release["tag_name"].startswith("dev-"):
                continue
            if release["draft"] or not release["prerelease"]:
                raise PublishError(f"Unexpected Dev release state: {release['tag_name']}.")
            assets = [asset for asset in release["assets"] if asset["name"].endswith(".apk")]
            if not assets:
                raise PublishError(f"Dev release has no APK: {release['tag_name']}.")
            for asset in assets:
                expected = asset.get("digest")
                if not expected or not re.fullmatch(r"sha256:[0-9a-f]{64}", expected):
                    raise PublishError(f"Missing SHA-256 for {asset['name']}.")
                with tempfile.TemporaryDirectory(dir=directory) as asset_dir:
                    command("gh", "release", "download", release["tag_name"], "--repo", REPO,
                            "--pattern", asset["name"], "--dir", asset_dir)
                    downloaded = list(Path(asset_dir).iterdir())
                    if len(downloaded) != 1 or downloaded[0].name != asset["name"]:
                        raise PublishError(f"Unexpected download for {asset['name']}.")
                    if "sha256:" + sha256(downloaded[0]) != expected:
                        raise PublishError(f"Digest mismatch for {asset['name']}.")
                    codes.append(apk_info(downloaded[0], aapt, apksigner)[0])
    return codes


def require_advance(code, previous):
    if not previous:
        raise PublishError("No previous Dev APKs found; refusing to infer a version history.")
    if code <= max(previous):
        raise PublishError(f"Dev versionCode {code} must exceed published maximum {max(previous)}.")


def publish(apk, aapt, apksigner):
    if command("git", "status", "--porcelain", "--untracked-files=all"):
        raise PublishError("Commit or remove all source changes before publishing.")
    commit = command("git", "rev-parse", "HEAD")
    branch = command("git", "symbolic-ref", "--short", "HEAD")
    if command("git", "remote", "get-url", "github-personal") != f"https://github.com/{REPO}.git":
        raise PublishError("Unexpected public remote URL.")
    remote = command("git", "ls-remote", "github-personal", f"refs/heads/{branch}")
    if remote.split() != [commit, f"refs/heads/{branch}"]:
        raise PublishError("Public branch must point exactly to the clean source commit.")
    code, version = apk_info(apk, aapt, apksigner)
    digest = sha256(apk)
    tag = f"dev-{version.removesuffix('-dev')}-{commit[:8]}-v{code}"
    if command("git", "ls-remote", "--tags", "github-personal", f"refs/tags/{tag}"):
        raise PublishError(f"Tag {tag} already exists.")
    existing = releases()
    if any(release["tag_name"] == tag for release in existing):
        raise PublishError(f"Release {tag} already exists.")
    require_advance(code, published_codes(existing, aapt, apksigner))
    notes = (
        "Sextant Dev is a locally built prerelease for the WearTAK Dev host, not a TAK.gov production build.\n\n"
        f"- Launcher: **WearTAK Plugin Sextant Dev**; plugin name: **Sextant Dev**.\n"
        f"- Package: `{PACKAGE}`\n- Version: `{version}` (versionCode `{code}`)\n"
        f"- Source: `{commit}`\n- APK SHA-256: `{digest}`\n"
        f"- Signing certificate SHA-256: `{SIGNER}`\n"
        "- SDK corresponding source: https://github.com/aegorsuch/weartak-plugin-sdk/tree/"
        "fc272bd6d55483c5196f008dd6ccbe924ea0aa2f\n\n"
        "The APK includes third-party notices and a hashed dependency inventory. "
        "Live host binding and device behavior remain unverified."
    )
    command("gh", "release", "create", tag, str(apk), "--repo", REPO, "--target", commit,
            "--prerelease", "--title", f"Sextant {version} (v{code})", "--notes", notes)
    print(f"https://github.com/{REPO}/releases/tag/{tag}")


def main():
    if len(sys.argv) != 4:
        raise PublishError("Usage: python ci/publish_dev_release.py APK AAPT APKSIGNER")
    publish(*(Path(arg).resolve(strict=True) for arg in sys.argv[1:]))


if __name__ == "__main__":
    try:
        main()
    except (PublishError, OSError, ValueError, KeyError, json.JSONDecodeError) as error:
        print(f"Dev publication refused: {error}", file=sys.stderr)
        sys.exit(1)
