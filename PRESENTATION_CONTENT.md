# SignSecure — Presentation Content

## Slide 1 — Title

**Secure Digital Signature System**  
SignSecure · RSA-2048 + RSA-PSS + SHA-256  
Data Security and Privacy Project

**Speaker notes:** Introduce the project as a local application that signs documents and detects content changes.

## Slide 2 — Introduction

- Digital files can be modified without visible evidence.
- A cryptographic hash gives a file a fixed-length fingerprint.
- A digital signature links that digest to a private key.

**Speaker notes:** Explain that the project signs a digest, not the full file through RSA, and verifies it using the matching public key.

## Slide 3 — Problem Statement

- Filenames and timestamps do not prove file contents are unchanged.
- A standalone hash does not authenticate who approved it.
- Files need a local integrity and key-based authenticity check.

**Speaker notes:** Describe the risk of silently edited assignments or reports and why a locally verifiable signature is useful.

## Slide 4 — Objectives

- Generate RSA-2048 keys locally.
- Stream SHA-256 and sign with RSA-PSS.
- Verify files and detect digest mismatches.
- Record history and generate verification reports.
- Optionally record browser-reported signing and verification coordinates.
- Optionally add a serial QR appendix page to a PDF copy before signing.

**Speaker notes:** Emphasize that all listed objectives map to working application features.

## Slide 5 — Existing System

- Informal file sharing often trusts filenames and visual inspection.
- Manual hashes can be compared but are easy to replace if unsigned.
- Online signing services may require sending files to a remote provider.

**Speaker notes:** Present these as common workflows and explain their limitations for a privacy-focused classroom demonstration.

## Slide 6 — Proposed System

- Local Flask web interface with same-origin REST API.
- RSA private key signs a SHA-256 digest.
- Public key verifies the digest in a `.sig` file.
- SQLite stores signatures and verification outcomes.
- Browser permission can add coordinates and reported accuracy to the audit metadata.
- An optional QR appendix carries the serial; the QR-marked PDF and its `.sig` must be kept together.

**Speaker notes:** Explain where files, keys, database records, and reports are stored locally. Location is optional, browser-reported metadata and is not authenticated by RSA-PSS.

## Slide 7 — Architecture

```text
Browser UI → Flask API → Crypto utilities
                    ↘ SQLite history
Crypto utilities → local keys / .sig files / reports
```

**Speaker notes:** Walk through the browser, API, cryptographic utility, and persistence layers. Mention temporary upload cleanup.

## Slide 8 — Technologies

- Python 3, Flask, `cryptography`, `pypdf`, `reportlab`, `qrcode[pil]`, SQLite
- Python 3, Flask, `cryptography`, SQLite
- HTML5, CSS3, vanilla JavaScript
- SHA-256, RSA-2048, RSA-PSS
- No ML, blockchain, external API, or cloud storage

**Speaker notes:** Explain the chosen stack and why a machine-learning model does not solve a cryptographic signing problem.

## Slide 9 — Working Methodology
1. Select file; optionally append a serial QR page to a PDF copy.
2. Stream SHA-256 of the exact file to be delivered.
3. Sign the 32-byte digest with RSA-PSS.
4. Save a JSON `.sig` file.
5. Recompute the current digest and verify signature.
6. Compare signed and current hashes.

**Speaker notes:** Mention use of `Prehashed(SHA256)` to make signing and verification hash the document exactly once.
For the QR demo, use a regular unsigned PDF and verify the downloaded QR-marked copy with its matching `.sig`. The QR is an identifier, not a replacement for the signature file.

## Slide 10 — Screenshots / Demo

- Dashboard and file hash preview
- Key generation and key status
- Signed document and signature download
- Verification result and hash comparison

**Speaker notes:** Insert screenshots from the running application. Demonstrate with `test_files/sample.txt`.

## Slide 11 — Results

- Original document: **VALID**, hash match **YES**.
- Edited document: **INVALID**, hash match **NO**.
- History and JSON/text reports record the outcome.

**Speaker notes:** Clarify that an invalid result means the signature did not validate for the submitted document/key combination; it does not prove exactly how or why the mismatch occurred.

## Slide 12 — Conclusion & Future Scope

- Demonstrates local integrity checks and public-key signatures.
- Protect the private key; this version stores it unencrypted.
- Future: encrypted key storage, archived public keys, authenticated metadata, trusted timestamps.

**Speaker notes:** Recap what was demonstrated and state clearly that identity certification and legal non-repudiation require additional trust infrastructure.
