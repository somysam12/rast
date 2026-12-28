#!/usr/bin/env python3
# -----------------------------------------------------------------------------
# MundoCore remote-guard blob generator.
#
# Produces the small encrypted file that MundoCore fetches from GitHub at every
# launch. The AES-256-GCM key is derived from:
#     (a) a long passphrase you keep in the source (PASSPHRASE / --passphrase), and
#     (b) the host app's signing-certificate SHA-256 (--fingerprint).
# Because (b) is read live from the running app, a host re-signed with a
# different keystore derives a different key and the blob will not decrypt --
# the engine then stays inert.
#
# Scheme (must stay identical in Java MundoRemote and native MundoRemote.cpp):
#     cert32  = raw 32 bytes of the fingerprint SHA-256
#     salt    = cert32 || b"MG-salt-v1"
#     key     = PBKDF2-HMAC-SHA256(passphrase, salt, iters=60000, dkLen=32)
#     aad     = b"mundo-guard-v1"
#     iv      = 12 random bytes
#     pt      = b"v=1\nstatus=<active|revoked>\nmagic=<MAGIC_HEX>\n"
#     blob    = iv(12) || ciphertext || tag(16)
#
# Usage:
#     python3 mundo_blob.py --fingerprint AA:BB:.. --passphrase "..." \
#             --status active --out guard.bin
# -----------------------------------------------------------------------------
import argparse, hashlib, json, os, re, sys
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ITERS      = 60000
AAD        = b"mundo-guard-v1"
SALT_SUFFIX= b"MG-salt-v1"
# Shared secret magic; also baked into the native/Java guard. Present in every
# genuine blob; a forged "active" blob can't contain it without the real key.
MAGIC_HEX  = "b6a4f2910c7d5e38e1049a7cf3652d8b"

def normalize_fp(fp: str) -> bytes:
    h = re.sub(r"[^0-9a-fA-F]", "", fp).lower()
    if len(h) != 64:
        sys.exit(f"fingerprint must be 64 hex chars after cleanup, got {len(h)}")
    return bytes.fromhex(h)

def derive_key(passphrase: str, cert32: bytes) -> bytes:
    salt = cert32 + SALT_SUFFIX
    return hashlib.pbkdf2_hmac("sha256", passphrase.encode("utf-8"), salt, ITERS, 32)

def build_blob(fingerprint: str, passphrase: str, status: str,
               engine: str = "on", redirect: str = "off", redirect_url: str = "") -> bytes:
    cert32 = normalize_fp(fingerprint)
    key    = derive_key(passphrase, cert32)
    lines  = [f"v=1", f"status={status}", f"magic={MAGIC_HEX}", f"redirect={redirect}"]
    if redirect == "on" and redirect_url:
        lines.append(f"redirect_url={redirect_url}")
    pt     = ("\n".join(lines) + "\n").encode("utf-8")
    iv     = os.urandom(12)
    ctag   = AESGCM(key).encrypt(iv, pt, AAD)   # ciphertext || tag
    blob   = iv + ctag
    if engine == "off":
        # Hard, un-patchable OFF: publish material that cannot decrypt anywhere.
        # Corrupt the GCM tag (last byte) so the authentication check always
        # fails -> every host gets verdict "no valid material" -> engine inert.
        b = bytearray(blob)
        b[-1] ^= 0xFF
        blob = bytes(b)
    return blob

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fingerprint", required=True, help="host signing cert SHA-256 (colons ok, any case)")
    ap.add_argument("--passphrase",  required=True, help="long secret passphrase (keep it in source only)")
    ap.add_argument("--status", default="active", choices=["active","revoked"],
                    help="active = engine may run; revoked = soft remote kill switch")
    ap.add_argument("--engine", default="on", choices=["on","off"],
                    help="off = publish an undecryptable blob (hard, un-patchable kill)")
    ap.add_argument("--redirect", default="off", choices=["on","off"],
                    help="soft remote-config redirect flag (patchable, not a security control)")
    ap.add_argument("--redirect-url", default="", help="https:// URL used when --redirect on")
    ap.add_argument("--config", default="", help="JSON file with status/engine/redirect/redirect_url (overrides flags)")
    ap.add_argument("--out", default="blob.bin")
    a = ap.parse_args()
    status, engine, redirect, redirect_url = a.status, a.engine, a.redirect, a.redirect_url
    if a.config:
        with open(a.config) as f:
            cfg = json.load(f)
        status       = cfg.get("status", status)
        engine       = cfg.get("engine", engine)
        redirect     = cfg.get("redirect", redirect)
        redirect_url = cfg.get("redirect_url", redirect_url)
    blob = build_blob(a.fingerprint, a.passphrase, status, engine, redirect, redirect_url)
    with open(a.out, "wb") as f:
        f.write(blob)
    print(f"wrote {a.out} ({len(blob)} bytes), status={a.status}, engine={a.engine}, redirect={a.redirect}")

if __name__ == "__main__":
    main()
