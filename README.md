# Zakura wallet libraries

The wallet layer of the Zakura stack: the librustzcash crates a wallet needs
that [`zakura-core/libraries`](https://github.com/zakura-core/libraries) does
not already ship, forked and rewired onto the published `zakura-*` crypto
crates.

`libraries` covers the proving stack and the crates that sit directly on top of
it — `zakura-primitives`, `zakura-keys`, `zakura-proofs`, `zakura-orchard`, the
halo2 family. It stops below the wallet layer, so a wallet consuming it still
resolves `zcash_client_backend` and `zcash_client_sqlite` from crates.io, which
drags the crates.io `orchard` and `zcash_primitives` back into the graph
alongside their Zakura forks. This repository closes that gap.

## What is vendored

| Directory | Published as | Forked from |
| --- | --- | --- |
| `librustzcash/pczt` | `zakura-pczt` | `zcash/librustzcash` |
| `librustzcash/zcash_client_backend` | `zakura-client-backend` | `zcash/librustzcash` |
| `librustzcash/zcash_client_sqlite` | `zakura-client-sqlite` | `zcash/librustzcash` |

Directory names and library target names keep their upstream spelling, so crate
sources and `use` paths are untouched; only the package name changes. This is
the convention `libraries` already follows.

**Membership rule.** A crate belongs here when it depends on the renamed crypto
stack and `libraries` does not already ship it. A crate that `zakura-*` resolves
from crates.io must *not* be vendored here — two copies of a package whose types
cross the boundary are two different types, and the build only fails later, in a
consumer. `zcash_address`, `zip321`, `zcash_protocol`, `zcash_transparent`,
`zcash_encoding` and `equihash` therefore stay on crates.io.

`zcash_client_sqlite` upstream also depends on `zcash_pool_migration`. Vizor
does not use the pool-migration engine, so this fork cuts that dependency
instead of carrying the crate. The ZIP 318 classification and send policy built
around the engine are removed too. A forward migration drops the schema they
left behind, so an existing database still opens. Anchor retention stays,
because Vizor's own migration depends on it.

## Layout

Three directories:

```text
librustzcash/   forked upstream crates   edited directly; upstream arrives as merges
wallet-lib/     the backend selector     hand-written
zakura/         new Zakura work          hand-written; includes Enhance PIR
```

The root `Cargo.toml` is generated; vendored Rust sources are edited directly
and maintained through vendor-branch merges. New crates belong in `wallet-lib/`
or `zakura/` and are listed in `layout.extra_members` in
`manifests/sources.toml`. Checked-in protobuf bindings have an explicit
regeneration command, separate from ordinary builds.

The [one-time IVK](zakura/one-time-ivk/README.md) crate provides shared
derivation of receiving keys that keep an account's spending authority with their
own incoming viewing keys, and refund memo helpers, with an Ironwood proof test for
mixed ordinary, refund, and incoming inputs. The
[NEAR Intents adapter](zakura/near-intents/README.md) (`zakura-near-intents`)
normalizes 1Click swap statuses into the observations one-time IVK stores record.
[Receiver PIR](docs/receiver-pir.md), the `receiver` product of the PIR packages,
provides the bounded network steps the wallet's recovery queue uses to find payments
to those keys in a receiver directory.

## How the rewiring works

Nothing is patched at the source level. `manifests/sources.toml` holds a
`[rewire]` table, and the generated root `Cargo.toml` turns each entry into a
Cargo dependency rename:

```toml
orchard = { version = "4.0.0", package = "zakura-orchard" }
```

The dependency key stays `orchard`, so every `orchard::` path in the vendored
sources keeps compiling, while the package that satisfies it is the fork. The
vendored crates inherit these through `workspace = true`. The small source
patches in this repository expose NU7 through the wallet APIs and remove the
obsolete ZIP 233 feature that Common no longer provides.

Taken from crates.io, the Zakura crates need no `[patch.crates-io]` entry. Package
names differ from their upstream originals, so consumers declare these crates
directly and every edge is explicit — the same reasoning `libraries` documents.
The generated entries at the end of the root `Cargo.toml` are only for the `lrz`
backend of `zakura-wallet-lib`; see [Selecting a backend](#selecting-a-backend).

## Wallet integration

See [Transparent PIR wallet integration](docs/transparent-pir-wallet-integration.md)
for the wallet architecture, API boundaries, data model, discovery, transaction
cases, and public/private query behavior.

## Development

See [docs/development.md](docs/development.md) for focused checks, build ownership,
explicit protobuf generation, and final validation. Agent guidance lives in
[AGENTS.md](AGENTS.md).

## Verify

```bash
./scripts/verify-zakura-graph.sh
```

Checks the workspace with all targets and all features, and the transparent PIR
adapter's library without features, then reads
`cargo metadata` to prove the resolved graph is Zakura-only: no crates.io
original of a forked crate is present, and no vendored crate appears twice.
Compiling alone would not prove this — an edge that escapes the rewiring builds
fine here and fails later where the two type families meet.

## Selecting a backend

`wallet-lib/` holds `zakura-wallet-lib`, which exists for code that has to build
for **both** Gemini and Vizor from one source tree — `zcash_voting` and the vote
commitment tree. It re-exports one family under stable names:

```rust
use zakura_wallet_lib::{client_backend, orchard};
```

```toml
# Vizor: complete Zakura capability set, the default
zakura-wallet-lib = "0.1.0-rc9.6"

# Gemini: equivalent upstream LRZ capability set
zakura-wallet-lib = { version = "0.1.0-rc9.6", default-features = false, features = ["lrz"] }
```

The two features are mutually exclusive. Cargo features are additive and there
is no way to enable a dependency when a feature is *off*, so the upstream
family needs its own named feature rather than being the implicit
`not(zakura)` case. Because `zakura` is the default, selecting `lrz` requires
`default-features = false`. Enabling both, or neither, is a compile error.

This repository tests the `lrz` backend with one librustzcash revision and
`rusqlite` 0.42. The librustzcash crates on crates.io still need `rusqlite` 0.37,
and a build can link only one SQLite. The five `[patch.crates-io]` entries at the
end of the root `Cargo.toml` select the revision. Cargo ignores the entries of a
dependency, so this is who copies them to their own workspace root:

| Workspace | Entries |
| --- | --- |
| A crate that offers both backends as features of its own | Needed, also to build only one backend. Its lock file covers all its features, and does not resolve with two versions of `rusqlite` |
| An application that uses `zakura-wallet-lib` with `zakura` alone, itself or through another crate | None of the five |
| An application that uses it with `lrz` alone, itself or through another crate | Optional. Without them it builds with the crates on crates.io and `rusqlite` 0.37, whose bundled SQLite 3.50.2 lacks the fix for RUSTSEC-2026-0459. With them it gets the tested revision, `rusqlite` 0.42 and SQLite 3.54.1, which has the fix |

A workspace that copies the entries adds one with the same revision for every
other librustzcash crate that it names itself. Otherwise the build has two copies
of that crate, whose types differ. For example, an application with its own
network type names `zcash_protocol`, because it implements
`zcash_protocol::zip315::Parameters`, which only this revision has.

A second kind of entry concerns a workspace that takes `zakura-wallet-lib` from
Git, with either backend. The facade takes `zakura-client-backend`,
`zakura-client-sqlite` and `zakura-pczt` by path, so they come from the same
commit. If the workspace also names a crate of this repository itself, by version,
Cargo takes that one from crates.io: a second copy, or a build that does not
resolve because of two versions of `rusqlite`. Add an entry with the commit of the
facade for each crate of this repository that the workspace names:

```toml
[patch.crates-io]
zakura-client-sqlite = { git = "<this repository>", rev = "<commit of zakura-wallet-lib>" }
```

A new version of `zakura-wallet-lib` that requires the Zakura crates released with
it cannot be packaged for crates.io until librustzcash releases its crates with
`rusqlite` 0.42: Cargo leaves the entries out of a package, and both versions of
`rusqlite` meet. With older Zakura versions `cargo package` still passes, but the
package then uses those published crates. After the librustzcash release the
entries can go.

`scripts/verify-wallet-lib-modes.sh` builds it each way and fails if a crate from
the other family appears, if disabled packages leak into an external
consumer's lockfile or Cargo metadata, or if the mutually-exclusive rules stop
holding. `zakura` and `lrz` are the only feature flags; each enables Orchard
and the complete capability set required by `zcash_voting`.

An end consumer that builds for exactly one stack does not need this crate at
all — it declares the packages it wants directly, as below.

## Consume from a wallet

The dependency keys keep their upstream names, so wallet source needs no changes:

```toml
zcash_client_backend = { version = "0.1.0-rc9.6", package = "zakura-client-backend" }
zcash_client_sqlite = { version = "0.1.0-rc9.6", package = "zakura-client-sqlite" }
pczt = { version = "0.1.0-rc9", package = "zakura-pczt" }
```

The crypto stack comes from crates.io as `zakura-*`; do not also declare the
upstream crates.

The features of `zakura-client-backend` for its Tor client choose the provider of
`rustls` that `tor::Client::create` installs if the application has installed none:

| Feature | Provider |
| --- | --- |
| `tor` | `aws-lc-rs`, which offers the hybrid post-quantum key exchange `X25519MLKEM768` first. The same as `tor-aws-lc-rs` |
| `tor-ring` | `ring`, which has no post-quantum key exchange |
| `tor-custom-provider` | None. The application installs one first, otherwise `create` returns `Error::MissingCryptoProvider` |

A provider that the application installed first is always used. Each feature links
only the provider it names. If `tor` and `tor-ring` are both enabled, both are
linked and `create` installs `aws-lc-rs`.

These features also choose the provider of `tonic`, for direct TLS connections to
lightwalletd that do not go through Tor. Without that, `rustls` panics on such a
connection when another dependency links a second provider and the application has
installed none. If `tonic` has both, it takes `ring`. With `tor-custom-provider`
the application installs its provider before any TLS connection. The features of
the same names in librustzcash choose only the provider of the Tor client.

This choice has two limits:

- **Applications that do their own TLS.** With `tor` or `tor-ring`, `tonic` refuses
  an `https://` address that has no TLS settings of `tonic`. This affects an
  application that passes `tonic` a connector which already does TLS, and does not
  enable `lightwalletd-tonic-tls-webpki-roots`, which has the same effect. Such an
  application gives `tonic` an `http://` address and sets the `https` address with
  `Endpoint::origin`, or it enables `tor-custom-provider` and installs a provider.
- **Other TLS clients.** The features do not choose the provider of any other
  `rustls` client of the application, for example `hyper-rustls`. Such a client
  still panics when a dependency links a second provider and the application has
  installed none. An application with such a client installs a provider when it
  starts, or enables `tor-ring` instead of `tor` when its other crates link `ring`.

## Working on the fork

`librustzcash/` is ours to change. Edit the files, commit, done — there is no
regeneration step and no patch series to keep in sync.

Upstream arrives as a merge. `vendor/librustzcash` is a branch holding pristine
upstream, pruned to the crates we vendor, with their directories at its root.
Moving to a new release updates that branch and merges it here:

```bash
./scripts/sync-upstream.sh                    # re-check the pinned release
./scripts/sync-upstream.sh <tag-or-commit>    # move to a new release
```

Because the vendor branch is unmodified upstream, the merge base is a real
upstream tree and git can tell our changes from theirs. Conflicts happen — that
is what carrying real changes costs — and the script stops (exit status 2) and
leaves the merge in place rather than guessing. Finish it, run
`scripts/generate-workspace.py`, set `ref` and `vendor_commit` in
`manifests/sources.toml`, then re-run the verification scripts. The scheduled
sync job commits that conflicted merge onto the automation branch and opens a
**draft** pull request instead of failing silently.

The root `Cargo.toml` stays generated, from the upstream workspace manifest the
vendor branch carries as `librustzcash/upstream-workspace.toml` and the rules in
`manifests/sources.toml`, including the `[patch.crates-io]` section. That is what
keeps the dependency rewiring out of merge territory: upstream bumps versions
on the same lines our renames touch, and generating the file means the two
never meet.

CI checks provenance rather than regenerating — the vendor commit recorded in
`manifests/sources.toml` must be an ancestor of `HEAD` — so a change pasted
into `librustzcash/` without a merge fails the build.

Not every upstream tag is consumable. Release candidates are cut before their
sibling crates are published, and upstream builds them against in-repo paths,
so a tag can call an API that does not exist in the crates.io release we
resolve. `zcash_client_sqlite-0.22.0-rc.8` is exactly that: it calls
`zcash_protocol::TxId::from_hex`, unpublished at the time of writing, so the
pin stays at `-rc.7`. The verification scripts are the gate; a sync that fails
them does not become a pull request.

## Automatic upstream updates

The **Sync upstream releases** workflow runs daily. It lists the upstream tags,
keeps those matching `tag_pattern` in `manifests/sources.toml` — the
`zcash_client_sqlite` release train, which is how `zcash_voting` selects its LRZ
version — and compares the highest semantic version against the current pin.
`allow_prerelease` decides whether a prerelease may be proposed automatically.

A newer release is synced, verified, and raised as a pull request on the
long-lived `automation/upstream-sync/librustzcash` branch. Nothing is
auto-merged. If the merge conflicts, verification is skipped and a **draft**
pull request is opened with the conflict markers committed, so someone can
check out the branch and finish the merge. A sync that merges cleanly but fails
verification still does not open a pull request. The same discovery runs
locally:

```bash
./scripts/discover-upstream-updates.py
```

Pull requests created with the default `GITHUB_TOKEN` do not trigger other
workflows, so a sync pull request shows no checks even though the sync job
verified the result before opening it. Setting an `UPSTREAM_SYNC_TOKEN` secret
that may open pull requests makes `verify.yml` run on the branch as well.

## Files

```text
librustzcash/           forked wallet-layer crates, edited directly
wallet-lib/             zakura-wallet-lib, the backend selector
zakura/                 new Zakura work
Cargo.toml              workspace manifest (generated)
manifests/sources.toml  layout, upstream pin, crate list, rewiring rules
scripts/
  sync-upstream.sh            move the vendor branch and merge it here
  update-vendor-branch.sh     record an upstream release on the vendor branch
  generate-workspace.py       root manifest from the upstream workspace
  verify-zakura-graph.sh      build and graph-purity check
  verify-wallet-lib-modes.sh  build the facade against each backend
  verify-vendor-ancestry.sh   the recorded vendor commit is an ancestor
  discover-upstream-updates.py
```

PIR integration uses separate [client, publisher and query-server packages](docs/pir-packages.md).
