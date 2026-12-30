# Installed release wheel acceptance

The ordinary test suite intentionally adds the checkout's `src` directory to
Python's import path. It therefore cannot establish that a built wheel is
complete. `scripts/check_installed_wheel.py` supplies a separate artifact gate.

For each exact wheel, it creates separate base and `[voice]` installations in
fresh virtual environments outside the checkout. The probe runs from a copied
script in an empty working directory with Python isolated mode, no inherited
Python path, and isolated home/configuration/cache directories. It rejects
checkout imports and imports outside the new environment.

The gate compares every tracked package file (except the generated version
module), plus native build outputs, with the installed bytes. It compiles every
packaged QML component, decodes all packaged QML images, parses control profiles,
loads the dependency's app icons and speed font, loads every console entry point,
and executes the four application version commands. Both installations must
pass `pip check`, match the source dependency declarations for that platform/extra,
and match the embedded version to wheel metadata. The voice installation must import the actual shared voice
modules and satisfy the wheel's active dependency requirements.

Mac native wheels additionally require bundled assets for the running
architecture, with no fallback to a user's cache. The gate verifies asset hashes
and the app signature, checks executable permissions, runs the speech server's
help command, checks the pinned Metal runtime against the installed voice
package, and runs the installed CLI through the real native app host. It does not download speech models, capture audio, or issue layout
commands.

The `Installed release wheels` workflow builds both `pycab-qt` and
`pycab-qt-nogpio` on Linux and Apple Silicon/Intel Macs. Routine package checks
call it. The release workflow also checks its exact portable and native wheel
files before uploading them for publication; successful source tests alone
cannot admit those artifacts. Results retain wheel hashes, installed origins,
resource counts, and base/voice outcomes.

To reproduce after building wheels:

```sh
python scripts/check_installed_wheel.py dist/*.whl dist-nogpio/*.whl --output /tmp/installed-wheel-results
```

For Mac release wheels, first build the assets with
`scripts/build_mac_voice_assets.sh`, build both wheel variants with `--wheel`,
and add `--native-voice` to the check. The source checkout must match the build;
its tracked files supply an independent completeness inventory.

## Linux system prerequisites

The first clean Linux check exposed a prerequisite hidden by the previous
no-GPIO-only CI installation: the full distribution's `lgpio` dependency needs
the system GPIO library when pip builds its extension. A clean Ubuntu install
failed at the linker with `cannot find -llgpio`. The artifact and release jobs
now install `liblgpio-dev`, `swig`, and the compiler toolchain alongside the Qt
system libraries. They continue testing both distributions in separate Python
environments; no dependency or assertion was removed.

For a full GPIO installation on Debian/Ubuntu, install the native prerequisites
first (`build-essential`, Python development headers, `swig`, and
`liblgpio-dev`). The no-GPIO distribution does not require those GPIO build
dependencies. These OS prerequisites are separate from pip's Python dependency
checks.

## Repeated installed-wheel regression campaign

`installed-soak.yml` builds each Linux wheel once, resolves and freezes a
separate `[voice]` environment for each distribution, and performs a fresh full
ordinary/native qualification for each variant before admitting iterations.
Each iteration then installs those wheels and frozen dependencies in two fresh
virtual environments outside either checkout. The complete ordinary suite and
functional native suite run for both variants. The original 300/1,800-second
phase deadlines, two native workers, four concurrent VMs, and 55-minute job
limit remain unchanged. Performance diagnostics remain separate.

Test support is copied outside the checkout; `src/pytrain_ui` is a symlink to
the installed package. No application source files are copied into that tree.
The independent file inventory comes from the pinned Git archive, so unrelated
working-tree edits cannot change acceptance. A virtual-environment startup
hook guards application imports and direct execution in parents, workers, and
native children. It rejects checkout payloads and records actual installed
origins. The outer pytest process also attests the assigned hash seed; nested
runner fixtures retain their own explicitly scoped receipts. The deliberate synthetic launcher/version/provenance fixtures are
identified separately; they do not count as installed application witnesses.

Every phase retains its original JSON, XML, log, package integrity result,
frozen environment, and per-process origin receipts. Separate phase steps
make failures visible before the rest of an iteration finishes. Remaining
phases and iterations continue after failures. The final summary reconciles
raw XML outcomes and exact case identities against the fresh qualifications;
skips remain visible and are counted separately. No soak iteration is retried
or relabeled.
