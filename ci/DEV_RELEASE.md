# Sextant Dev releases

Dev uses a separate package and signer. Release versioning and signing are unchanged.
Before each Dev publication, increase the Dev-only `versionCode` in
`app/build.gradle.kts` beyond every prior public or sideloaded Dev build, commit
the change, and push the exact source commit to the public branch. Build and
sign from that clean commit, and verify the APK, labels and tests.

Run `python ci/publish_dev_release.py APK AAPT APKSIGNER` with paths to the signed
APK and Android build tools. It downloads and checks every public Dev release
APK, then refuses publication unless the new code is strictly higher. It also
requires the Dev package and signer, a clean checkout and a matching public
branch. Do not publish Dev APKs by bypassing this guard.

Only one publisher may run at a time: the public-release check and publication
are not an atomic transaction. Keep existing assets intact. This check cannot
see private or sideloaded APKs, so account for their codes separately.
