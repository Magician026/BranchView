# BranchView runtime

The v1.4.0 Apple Silicon ZIP bundles CPython 3.14.4 from Astral’s
[python-build-standalone release 20260414](https://github.com/astral-sh/python-build-standalone/releases/tag/20260414).
The interpreter runs the local reader with Python isolated mode and bytecode writes disabled.
The source repository contains the build scripts and notices. It does not vendor an interpreter.

## Attribution

The packaged runtime includes the [CPython license](https://github.com/python/cpython/blob/v3.14.4/LICENSE)
in `PYTHON-LICENSE.txt`. The 19 upstream notices under `licenses/` were copied from
`python/licenses/` in `cpython-3.14.4+20260414-aarch64-apple-darwin-pgo+lto-full.tar.zst`.
The archive SHA-256 matched the upstream manifest at
`4ee5d2924952a3f58638a7a9f4181e020b2c14337734a2d6fbc00a8aa08eedac`.
The notice set includes licenses for components omitted from the trimmed distribution.

## Building a release

Use `scripts/fetch_runtime.sh` with [uv](https://github.com/astral-sh/uv).
The script prints the build command. Confirm the upstream BUILD identifier
and update these notices whenever the runtime changes.

The default build uses an ad-hoc signature. Maintainers with an existing
Developer ID Application identity can set `SIGNING_IDENTITY` and run
`scripts/sign_and_notarize.sh /path/to/BranchView.app`. The script stops
after signing unless `NOTARY_PROFILE` names an existing notarytool
keychain profile. When that profile is provided, it submits the application
to Apple, waits for a result, staples the ticket and checks the bundle.
