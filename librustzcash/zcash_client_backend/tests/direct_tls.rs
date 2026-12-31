//! TLS connections that do not go through Tor, in a build with a Tor feature.
//!
//! This is a test binary of its own, because it needs a process in which nothing has
//! installed a `rustls` provider.
#![cfg(all(
    feature = "lightwalletd-tonic-tls-webpki-roots",
    any(feature = "tor-ring", feature = "tor-aws-lc-rs")
))]

use tonic::transport::{ClientTlsConfig, Endpoint};

/// `rustls` refuses to choose when a build links more than one provider, and panics. So the
/// feature that selects the provider of the Tor client also selects the one of `tonic`.
#[test]
fn endpoint_without_an_installed_provider_accepts_tls() {
    let endpoint = Endpoint::from_static("https://example.com");

    let result = endpoint.tls_config(ClientTlsConfig::new().with_webpki_roots());

    assert!(result.is_ok());
}
