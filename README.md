# MundoCore remote guard — files for repo `somysam12/rast` (branch `main`)

The MundoCore engine fetches `blob.bin` from this repo at every launch and
decrypts it with a key derived from (your passphrase + the host app's LIVE
signing certificate). No valid, decryptable, `active` blob → the engine stays
inert. This is fail-closed, so these files MUST be present on `main`.

## Files and where they go (repo paths)
- `config.json`                   → repo root  (the ONLY file you edit to control the engine)
- `blob.bin`                      → repo root  (generated; the workflow overwrites it)
- `tools/mundo_blob.py`           → `tools/mundo_blob.py`
- `.github/workflows/rotate.yml`  → `.github/workflows/rotate.yml`

## One-time setup
1. In the repo: Settings → Secrets and variables → Actions → add two secrets:
   - `MUNDO_FINGERPRINT` = your app signing-cert SHA-256 (colons ok)
   - `MUNDO_PASSPHRASE`  = the SAME passphrase you set in the app
     (`MUNDO_GUARD_PASSPHRASE` in the app's `gradle.properties`)
2. Run the workflow once: Actions → "rotate-guard-blob" → Run workflow.
   It generates `blob.bin` from `config.json` + the secrets and commits it.
3. Confirm the raw URL resolves in a browser:
   https://raw.githubusercontent.com/somysam12/rast/main/blob.bin

The bootstrap `blob.bin` committed here is generated with the app's PLACEHOLDER
passphrase, so the engine runs out-of-the-box for a first test. For real
security, change the passphrase in BOTH places (app + `MUNDO_PASSPHRASE` secret)
and re-run the workflow.

## Controlling the engine remotely — edit `config.json`, commit
- `"engine": "on"`  → normal valid blob → engine runs (for correctly-signed hosts).
- `"engine": "off"` → the workflow publishes an UN-DECRYPTABLE blob → every host
  goes inert. This is the HARD kill switch: there is no valid material to run on,
  so it cannot be bypassed by patching an if-statement.
- `"status": "revoked"` → soft kill (blob still decrypts but says revoked; the
  app refuses it). Instant, but an app patched to ignore `status` could skip it;
  prefer `"engine": "off"` for a hard stop.
- `"redirect": "on"`, `"redirect_url": "https://…"` → SOFT remote-config. The
  engine exposes this validated https URL to route to. NOTE: this one is a
  convenience toggle, NOT a security control — a determined reverse engineer can
  strip it. https only; a bad/empty URL is ignored (no redirect, no crash).

Every change takes effect on the NEXT app launch (no caching; re-verified each time).
