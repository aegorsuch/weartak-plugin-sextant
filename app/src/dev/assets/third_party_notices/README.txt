Sextant Dev runtime dependencies

runtime-components.json records the resolved runtime artifacts, their SHA-256
hashes, and license declarations from their published Maven POMs. The
ListenableFuture license is inherited from its Maven parent POM. License texts
and upstream notices for MapLibre Native, MapLibre Compose, MapLibre SpatialK,
Apache-2.0 dependencies, and OkHttp's public suffix data accompany this file.

The WearTAK plugin SDK release AAR listed in runtime-components.json was
provided for this build. Its corresponding source revision is linked there.
The SDK owner's later license declaration covers their original code under
GPL-3.0-or-later, not third-party components; that later revision is not the
revision used for this AAR. The owner confirmed permission to redistribute the
SDK under GPL-3.0 terms. GPL-3.0.txt contains the license text.

Online map tiles, glyphs, fonts, and other remote data are not included in the
APK and remain subject to their providers' terms and attribution requirements.
