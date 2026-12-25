import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import publish_dev_release as publisher


class DevReleaseTest(unittest.TestCase):
    def test_requires_strictly_increasing_code(self):
        publisher.require_advance(591, [590, 590])
        for code in (589, 590):
            with self.subTest(code=code), self.assertRaises(publisher.PublishError):
                publisher.require_advance(code, [590, 590])
        with self.assertRaises(publisher.PublishError):
            publisher.require_advance(591, [])

    def test_apk_requires_dev_package_and_signer(self):
        badging = "package: name='com.weartak.plugin.sextant.dev' versionCode='591' versionName='5.9.0-dev'"
        signature = f"Signer #1 certificate SHA-256 digest: {publisher.SIGNER}"
        with patch.object(publisher, "command", side_effect=[badging, signature]):
            self.assertEqual((591, "5.9.0-dev"), publisher.apk_info(Path("a.apk"), "aapt", "signer"))
        with patch.object(publisher, "command", return_value=badging.replace(".dev'", "'")):
            with self.assertRaises(publisher.PublishError):
                publisher.apk_info(Path("a.apk"), "aapt", "signer")
        with patch.object(publisher, "command", side_effect=[badging, signature.replace(publisher.SIGNER, "0" * 64)]):
            with self.assertRaises(publisher.PublishError):
                publisher.apk_info(Path("a.apk"), "aapt", "signer")

    def test_refuses_unverifiable_dev_release_history(self):
        missing_apk = {"tag_name": "dev-test", "draft": False, "prerelease": True, "assets": []}
        with self.assertRaises(publisher.PublishError):
            publisher.published_codes([missing_apk], "aapt", "signer")
        missing_digest = {**missing_apk, "assets": [{"name": "dev.apk", "digest": None}]}
        with self.assertRaises(publisher.PublishError):
            publisher.published_codes([missing_digest], "aapt", "signer")

    def test_equal_version_never_creates_release(self):
        commit = "a" * 40
        responses = [
            "", commit, "dev-branch", f"https://github.com/{publisher.REPO}.git",
            f"{commit}\trefs/heads/dev-branch", "",
        ]
        with patch.object(publisher, "command", side_effect=responses) as run, \
             patch.object(publisher, "apk_info", return_value=(590, "5.9.0-dev")), \
             patch.object(publisher, "sha256", return_value="b" * 64), \
             patch.object(publisher, "releases", return_value=[]), \
             patch.object(publisher, "published_codes", return_value=[590]):
            with self.assertRaises(publisher.PublishError):
                publisher.publish(Path("a.apk"), Path("aapt"), Path("signer"))
        self.assertFalse(any(call.args[:3] == ("gh", "release", "create") for call in run.call_args_list))


if __name__ == "__main__":
    unittest.main()
