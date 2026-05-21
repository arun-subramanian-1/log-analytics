# macOS Agent

LaunchDaemon wrapper for `portal-agent`.

```bash
cd ../core && cargo build --release

./target/release/portal-agent register --hostname $(hostname) --os macos
./target/release/portal-agent upload --case-id <CASE_ID> --file /var/log/app.log --log-type macos_unified
```

Production: notarize binary, install to `/Library/Application Support/PortalAgent/`.
