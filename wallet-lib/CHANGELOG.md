# Changelog
All notable changes to this library will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this library adheres to Rust's notion of
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- The `lrz` backend is built on the librustzcash NU8 release generation: `orchard` 0.17,
  `zcash_keys` 0.18, `zcash_primitives` 0.32, `zcash_client_backend` 0.26,
  `zcash_client_sqlite` 0.24 and `pczt` 0.11, required with carets.
- This repository builds and tests the `lrz` backend with the librustzcash revision `c10877be`
  and `rusqlite` 0.42, through five `[patch.crates-io]` entries in its root manifest. A crate
  that offers both backends copies them, also to build only one. "Selecting a backend" in the
  README of the repository says who else needs them.
- The default Zakura backend moves to `rusqlite` 0.42 and to `arti-client` 0.49. An application
  that uses `rusqlite` itself moves to 0.42 too, because a build can link only one SQLite.
- The `tor` feature of the Zakura backend's `zakura-client-backend` uses the `aws-lc-rs`
  provider of `rustls` instead of `ring`, also for direct TLS connections to lightwalletd.
  Enable `tor-ring` instead to keep `ring`, or `tor-custom-provider` to install another one.
  This crate enables none of them.
- Against `0.1.0-rc9.6`, the `lrz` backend's re-exported crates change for consumers as below.
  Some of these changes are only in the revision above, not yet in the published crates.
  - `client_sqlite` implements `WalletRead` and `WalletWrite` for a `WalletDb` only if its
    network parameters also implement `zcash_protocol::zip315::Parameters`, which gives the
    ZIP 315 address epoch at a height. `init_wallet_db` and
    `WalletMigrator::init_or_migrate` have the same bound. The networks of `zcash_protocol`
    implement it; an application with its own network type implements it too.
  - `keys`: `UnifiedAddressRequest::AllAvailableKeys` and
    `UnifiedIncomingViewingKey::to_receiver_requirements` take that epoch. Since NU8
    activation, the default address of a key that can derive an Orchard receiver has no
    Sapling receiver. `client_backend::data_api::WalletRead` requires `get_default_address`
    and `get_last_generated_address`, which select the address to show by block height.
  - `keys`: the new module `keys::zip273` and new items of `address` and `keys` cover
    post-quantum transparent receivers, for example `address::TransparentReceiver::Zip273`.
    The published `zcash_keys` 0.18 has them as `keys::transparent::pq` and
    `address::TransparentReceiver::PqP2sh`.
  - `PoolType::Transparent` holds a `TransparentPool`, which distinguishes legacy from
    post-quantum transparent value, and `PoolType::TRANSPARENT` is removed.
    `client_backend::fees::ChangeValue::transparent` becomes `legacy_transparent` and
    `zip273_pq_transparent`. The transaction output views of `client_sqlite` report a
    post-quantum output with the new pool code `5`. The published `zcash_client_sqlite` 0.24
    reports it with `0`.
  - `client_backend`: `WalletWrite` requires `queue_recovery`, and `scanning::ScanPriority`
    has a new `PriorityRecovery` variant.
  - `client_backend`: the `tor` feature uses the `aws-lc-rs` provider of `rustls` instead of
    `ring`. Enable `tor-ring` instead to keep `ring`, or `tor-custom-provider` to install
    another one.
  - `client_sqlite`: opening a wallet database applies new migrations, which cannot be
    undone. One of them, `expose_default_addresses`, records missing default addresses of
    accounts whose viewing key gained an item.
  - `client_backend`: `propose_transfer`, `propose_standard_transfer_to_address`,
    `propose_send_max_transfer`, `propose_shielding`, `propose_shielding_coinbase` and
    `shield_transparent_funds` take a `max_transaction_size: MaxTransactionSize` argument,
    and `ProposalError::TransactionTooLarge` now means a transaction larger than that bound.
    A call that omits the argument stops compiling; pass `MaxTransactionSize::default()` for
    the default relay limit of ZIP 273.
  - `client_backend::proto` is lightwallet-protocol v0.7.0. A struct literal of
    `compact_formats::CompactTx`, `service::LightdInfo` or `service::GetAddressUtxosReply`
    stops compiling until it sets the new fields or ends with `..Default::default()`, and an
    exhaustive `match` on `service::PoolType` must handle `PqTransparent`.
  - `client_sqlite`: `get_wallet_summary`, `get_transparent_balances` and
    `get_wallet_snapshot` count a transparent or post-quantum output as spendable only once
    a payment may spend it, that is, once it has the confirmations that `ConfirmationsPolicy`
    requires of it for `SpendPurpose::Payment`, whatever `allow_zero_conf_shielding`.
    Transparent or post-quantum change that lacks only those confirmations is reported in
    `Balance::change_pending_confirmation`. Nothing fails to compile, but a wallet shows
    different spendable and pending amounts; check any UI or test that reads them.
  - `client_backend`: `propose_shielding` takes `&[TransparentReceiver]`.
    `WalletRead::get_transparent_receivers` also returns watched post-quantum receivers.
    Proposals are checked against the ZIP 218 action limits, and one that exceeds them is
    refused with `ProposalError::ShieldedActionLimitExceeded`.
  - `client_backend`: `WalletRead` requires `get_pq_receiver_for_index` and `WalletWrite`
    requires `register_pq_spending_key`, and `InputSource` gains
    `select_spendable_pq_outputs`, which returns no outputs unless a backend overrides it.
    `AccountBalance::pq_balance` reports post-quantum transparent funds. The wallet now
    requests the mined history of each watched post-quantum P2SH receiver as a
    `TransactionsInvolvingAddress` request, whose `lookup_address` gives the address to
    query lightwalletd with. A wallet can propose transfers to an account's post-quantum
    receiver and spend post-quantum transparent coins.
  - `client_sqlite` spends post-quantum transparent coins and reports their history and
    balances. Opening a wallet database applies the new `pq_address_history`,
    `pq_spending_keys` and `v_transactions_pq` migrations.
  - `pczt`: the `unstable-pczt-v3` feature is removed and the PCZT v3 encoding is part of
    the stable API. `roles::signer::Signer::new` takes the signer's network and refuses an
    output whose `user_address` is not an address of that network holding the output's
    receiver. The Signer also verifies the note commitment of an output whose `user_address`
    is set.
  - A Revision 0 unified address, UFVK or UIVK without a Sapling or Orchard item is now
    refused, also when it holds an item of an unknown typecode, which was counted as
    shielded before.
  - `zip321` moves to 0.11.0, which accepts all-uppercase Bech32 and Bech32m recipient
    addresses.
  - `client_backend` wallet APIs that name a transparent receiver (`InputSource`,
    `WalletRead`, `TransparentBalances`, `TransactionsInvolvingAddress`,
    `WalletTransparentOutput`, `TransparentAddressMetadata`, `ProposalError`) take or return
    `keys::address::TransparentReceiver` instead of `TransparentAddress`, and
    `TransparentKeyOrigin` has a new `Pq` variant. `WalletTransparentOutput::{txout,
    recipient_address}` panic for a post-quantum coin; use `coin` and `recipient`.
  - `client_sqlite` stores an output that pays one of the wallet's post-quantum P2SH
    receivers, where `put_received_transparent_utxo` refused it before, and counts it in
    the unshielded balances. It selects such an output only for a version 7 transaction, for
    an account with a spending key, once the public key of the receiver is registered, for
    example with `WalletWrite::register_pq_spending_key`. Opening a wallet database applies
    the new `pq_external_addresses` and `pq_transparent_coins` migrations, which store the
    receivers and the outputs. `pq_spending_keys`, named above, stores the public keys.
  - In the revision above, a Revision 2 Unified Full Viewing Key that holds a post-quantum item
    (typecode `0x04`) now decodes, and `keys` derives its incoming viewing key and addresses.
    A Revision 0 full or incoming viewing key with such an item is refused, and `client_sqlite`
    refuses to import an account with a full viewing key that holds one. The published
    `zcash_address` 0.15 instead decodes these keys and keeps the item as an unknown one. Only
    in a Revision 2 incoming viewing key does it read the item, as a list of post-quantum
    receivers.
  - In the revision above, `keys::UnifiedFullViewingKey::to_unified_incoming_viewing_key`
    returns a `Result`. It fails for a key with a post-quantum item that the crate cannot
    interpret.
  - Bech32 and Bech32m decoding of addresses, viewing keys and extended keys refuses an
    encoding with nonzero or more than 4 trailing padding bits, which was accepted before.
  - `orchard` 0.17.0 changes its PCZT API: `pczt::Bundle::anchor` is
    `None` for a deferred anchor and `pczt::Updater::set_anchor` returns a `Result`.

## [0.1.0-rc9.6] - 2026-10-30

### Changed

- Use backend and SQLite `0.1.0-rc9.6` for the Zakura backend.
- The `lrz` backend requires the final upstream releases: `zcash_client_backend` 0.25.0,
  `zcash_client_sqlite` 0.23.0, `zcash_keys` 0.17.0, `pczt` 0.10.0 and `zcash_primitives` 0.31.0.

## [0.1.0-rc9.5] - 2026-10-26

### Changed

- Use backend and SQLite `0.1.0-rc9.5` for the Zakura backend.

## [0.1.0-rc9.4] - 2026-10-23

### Changed

- Use backend and SQLite `0.1.0-rc9.4` for the Zakura backend.

## [0.1.0-rc9.3] - 2026-10-20

### Changed

- Use the stable Common `4.0.0` dependency family, with compatible requirements
  for downstream consumers.
- Use backend and SQLite `0.1.0-rc9.3` and PCZT `0.1.0-rc9` for the Zakura backend.

## [0.1.0-rc9.2] - 2026-10-20

### Changed

- Use backend and SQLite `0.1.0-rc9.2` and PCZT `0.1.0-rc8` for the Zakura
  backend, including the new scan helpers and NU7 wallet acceptance checks.

- Updated the published Zakura Common dependency family to `4.0.0-rc3`.
  Compatible newer releases are allowed so consumers can share Common packages
  with the node libraries without matching exact dependency pins.

## [0.1.0-rc9] - 2026-10-19

### Changed

- Updated the Zakura Common dependency family to `4.0.0-rc2`, including the
  Orchard backend and proof API changes. The Zakura backend no longer enables
  the removed `unstable-voting-circuits` feature.

- Update the Zakura backend and SQLite dependencies to `0.1.0-rc9.1` and
  PCZT to `0.1.0-rc7`, including one-time key discovery and NU7 block-spacing support.


## [0.1.0-rc8] - 2026-10-14

### Changed

- Updated the Zakura Common stack to 3.0.0, including the shared note-encryption
  fork, and raised the minimum supported Rust version to 1.97.
- Updated the selectable upstream backend to the prerelease family using
  stable bip32 0.6 so both backends can resolve in the same workspace lockfile.

- Update the Zakura backend and SQLite dependencies to `0.1.0-rc9`, including
  one-time incoming keys and the private recovery and receipt retry changes.
- Update the PCZT dependency to `zakura-pczt 0.1.0-rc6` for Common 3.0.0.

## [0.1.0-rc7] - 2026-10-13

### Packaging

- Include the MIT and Apache license texts in the crate package.

### Changed
- Updated the Zakura PCZT dependency to `zakura-pczt 0.1.0-rc5`.
- Pinned the Common v2 dependencies exactly so a fresh consumer cannot select
  `2.1.0` while this facade requires the `2.0.0` family.
- Updated backend and SQLite dependencies to `0.1.0-rc8`.

## [0.1.0-rc6] - 2026-09-27

### Changed
- Updated the Zakura backend and SQLite dependencies to `0.1.0-rc7`.

### Removed
- The facade's unused `zakura-pir-enhance` feature. Enhance PIR APIs are now
  always present in the backend and are included with SQLite Orchard storage;
  applications still depend on the `zakura-pir-enhance` client directly.

## [0.1.0-rc5] - 2026-09-09

### Changed
- Updated the complete Zakura cryptography stack to the stable 1.2 release
  family.
- Updated the Zakura wallet crates to `zakura-pczt 0.1.0-rc3`,
  `zakura-client-backend 0.1.0-rc5`, and
  `zakura-client-sqlite 0.1.0-rc5`.

## [0.1.0-rc4] - 2026-08-28

### Changed
- Updated the Zakura cryptography stack to the stable 1.0 release family.
- Made the Zakura wallet stack the default and kept LRZ as the explicit
  `default-features = false, features = ["lrz"]` alternative.
- Exposed Zakura dependencies under their clean upstream crate names while
  retaining `lrz-*` aliases for the upstream stack.
- Replaced the weak cross-family capability selectors with two complete
  backend modes: `zakura` and `lrz`. Each includes Orchard and the capability
  set required by `zcash_voting`, while keeping the unselected family out of
  downstream lockfiles and metadata.
- Pinned the RC5 Zakura family exactly so fresh downstream lockfiles cannot
  select newer RCs with a higher Rust version or incompatible type family.
- Updated the Zakura cryptography stack to the RC5 release family and raised
  the MSRV to Rust 1.91.

## [0.1.0-rc3] - 2026-08-25

### Changed
- Updated the Zakura wallet backend to `zakura-client-backend 0.1.0-rc3`
  and `zakura-client-sqlite 0.1.0-rc3`, which prioritize scanning the Ironwood
  era before older history during wallet recovery.

## [0.1.0-rc2] - 2026-08-21

### Changed
- Updated the Zakura backend to the RC3 cryptography family through
  `zakura-pczt 0.1.0-rc1`, `zakura-client-backend 0.1.0-rc2`, and
  `zakura-client-sqlite 0.1.0-rc2`.

## [0.1.0-rc1] - 2026-08-19

### Added
- Added the selectable upstream and Zakura wallet backend facade.
