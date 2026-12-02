# SECURE DIGITAL SIGNATURE SYSTEM

**SignSecure: RSA-2048 + RSA-PSS + SHA-256**  
Data Security and Privacy academic project

## 1. Title

Secure Digital Signature System for Local Document Integrity Verification.

## 2. Abstract

SignSecure is a local web application that demonstrates how cryptographic hashes and public-key signatures can detect changes to digital documents. It computes SHA-256 incrementally, signs the precomputed digest with RSA-2048 and RSA-PSS, saves a structured `.sig` file, and verifies that file against a selected document. The application stores signature records and verification outcomes in SQLite. The system is implemented with Python, Flask, the `cryptography` package, SQLite, HTML, CSS, and vanilla JavaScript. It requires no cloud service, external API, blockchain, or machine learning model. The project is an educational demonstration and does not provide identity certification or legally trusted timestamps.

## 3. Introduction

Digital documents can be copied and edited without visible physical evidence. A recipient therefore needs a way to check whether a file still matches a previously approved version and whether an authorized key created a signature for it. Hash functions represent file contents with fixed-length digests; digital-signature algorithms let a private-key holder authenticate a digest for public verification.

## 4. Background

Cryptographic systems use hash functions, symmetric keys, public/private key pairs, and digital signatures to support information security. A digital signature is generated with a private key and checked with a public key. A secure hash makes it practical to sign a digest rather than process a large document in the asymmetric operation. SignSecure uses SHA-256 for the digest and RSA-PSS for the signature scheme.

## 5. Problem Statement

Users exchanging documents need a practical method to detect accidental or intentional modifications and to associate a document with a signing key. A plain file copy or filename does not provide this assurance. The project implements a local workflow for signing and verifying files without transmitting their contents to a remote service.

## 6. Objectives

- Generate and locally manage RSA-2048 public/private key pairs.
- Compute document SHA-256 hashes using streaming reads.
- Produce RSA-PSS signatures over precomputed SHA-256 digests.
- Verify signature files and detect a mismatch after document changes.
- Maintain signature and verification history in SQLite.
- Produce readable JSON and text reports.
- Record optional browser-reported coordinates and accuracy for signing and verification.
- Present the workflow through a responsive accessible dashboard.

## 7. Scope

The application supports arbitrary non-empty files up to 50 MB. The browser submits files only to the Flask process on the same computer. It supports one currently active RSA key pair, a local SQLite database, JSON signature files, and local verification reports. With browser permission, it records coordinates and reported accuracy when a user signs or verifies; it does not reverse-geocode coordinates or contact an external location service. The system does not provide remote identity validation, multi-user accounts, certificate authority integration, trusted time, or encrypted private-key storage.

## 8. Existing System

Common informal workflows rely on filenames, file-sharing timestamps, or visual inspection to decide whether a file was changed. Some online signing services centralize documents and key operations. A manually computed hash can help compare content, but does not alone authenticate who created the reference digest.

## 9. Limitations of Existing System

Filenames and timestamps can be changed and do not prove content integrity. Visual review is not reliable for binary or large documents. An unsigned hash can be replaced together with the file. Online services introduce connectivity and data-handling considerations that may not suit a classroom demonstration.

## 10. Proposed System

SignSecure hashes a file locally, signs the digest with RSA-PSS, and stores the signature in a structured file. Verification recomputes the current document digest, verifies the signature using the configured public key, and checks digest equality. When browser permission is granted, coordinates and reported accuracy are included as descriptive signing and verification metadata. SQLite records signing and verification activity, and the report module saves local summaries.

## 11. Advantages

- Detects document-content differences through a signed digest.
- Demonstrates private/public key roles with standard cryptographic APIs.
- Processes documents locally and supports offline operation after dependency installation.
- Streams document hashing to limit memory use.
- Keeps private-key bytes out of the database and frontend response.
- Saves searchable signature history and verification reports.

## 12. System Requirements

### 12.1 Software Requirements

- Python 3.10 or later.
- Flask 3.x, `cryptography`, `pypdf`, and `reportlab`.
- Windows, macOS, or Linux with a modern browser.
- No external service or frontend build system.

### 12.2 Hardware Requirements

A general-purpose computer with a modern processor, at least 2 GB RAM, and disk space for Python dependencies, local keys, signatures, logs, reports, and the SQLite database. RSA key generation is computationally more expensive than hashing, but RSA-2048 is suitable for a small local demonstration.

## 13. System Architecture

The browser presents pages and submits same-origin HTTP requests to the Flask API. Flask routes validate input and call modular crypto utilities. The utility layer stages an upload to a generated temporary path, never an uploaded path, streams SHA-256, and removes the temporary file. Keys and signatures are local files; metadata and history are stored in SQLite. Reports are local JSON/text files.

```text
Browser (HTML/CSS/vanilla JS)
            │ same-origin REST
            ▼
Flask API ─────── SQLite history
   │   │
   │   ├──────── keys/private_key.pem + public_key.pem
   │   ├──────── signatures/*.sig
   │   └──────── reports/*.json and *.txt
   ▼
cryptography: RSA-PSS / SHA-256
```

## 14. Data Flow

**Signing:** Select file → stream SHA-256 → create the SignSecure RSA-PSS `.sig` → for PDFs, embed a visible PDF signature with a transparent signer barcode above it → record signature metadata in SQLite.  
**Verification:** Select document and `.sig` → validate JSON fields and strict base64 → stream current SHA-256 → load local public key → verify the signed digest and key fingerprint → compare current and signed digest → record result → optionally create a report.

## 15. Module Description

- `run.py`: starts the Flask server on loopback.
- `backend/config.py`: defines paths and the 50 MB limit.
- `backend/database.py`: creates SQLite tables, connections, and transactions.
- `backend/crypto/hashing.py`: streaming SHA-256.
- `backend/crypto/key_manager.py`: creates and loads RSA-2048 keys and fingerprints public keys.
- `backend/crypto/signer.py`: RSA-PSS digest signing using `Prehashed(SHA256)`.
- `backend/crypto/verifier.py`: matching verification operation.
- `backend/utils/file_utils.py`: generated-name temporary upload staging and cleanup.
- `backend/utils/pdf_signature.py`: embeds the visible PDF signature block and transparent Code 128 barcode; the barcode encodes the certificate subject name and a certificate fingerprint prefix.
- `backend/utils/validators.py`: validates signature metadata and strict base64 content.
- `backend/routes/keys.py`: key status, generation, and public-key export.
- `backend/routes/signing.py`: health, dashboard statistics, hashing, signing, signed-PDF and bundle downloads.
- `backend/routes/verification.py`: signature validation, file comparison, and verification history.
- `backend/routes/history.py`: signature history and record details.
- `backend/routes/reports.py`: local JSON/text report generation and download.
- `frontend/js/api.js`: same-origin API calls and upload helpers.
- `frontend/js/app.js`, `ui.js`, `state.js`: navigation, theme, modal, toast, and shared state.
- `frontend/js/dashboard.js`, `signing.js`, `verification.js`, `history.js`, `keys.js`: page-specific behavior.
- `frontend/css/`: dashboard styling and responsive layout.

## 16. Algorithms

### 16.1 SHA-256 Hashing

The file is opened in binary mode and read in bounded chunks. Each chunk is passed to a SHA-256 hash context. The final digest is formatted as 64 hexadecimal characters. Hashing is deterministic: the same bytes yield the same digest, while a content change is expected to alter it.

### 16.2 RSA Explanation

RSA uses a public key and a mathematically related private key. SignSecure generates a 2048-bit key with public exponent 65537 using the `cryptography` library. The private key creates signatures; the public key checks them. RSA arithmetic is not implemented manually.

### 16.3 RSA-PSS Explanation

RSA-PSS (Probabilistic Signature Scheme) is a signature padding construction for RSA. The implementation uses MGF1 with SHA-256 and `PSS.MAX_LENGTH` for the salt length. The library provides the padding and signature primitives.

### 16.4 Exact Digest Scheme

The application streams the document through SHA-256 exactly once. It converts the 32-byte digest to bytes and signs it with `utils.Prehashed(hashes.SHA256())`. Verification uses the same prehashed digest and parameters. It does not hash the digest a second time. Signature validity and document hash equality are checked separately.

## 17. Implementation

The application factory establishes directories, initializes the SQLite schema, installs routes, and serves the static frontend. Each upload is streamed to an internally generated temporary name and deleted after the operation. HTTP responses use JSON. Oversized requests, missing keys, invalid JSON, malformed signatures, and local file errors receive handled responses. Technical exceptions are written to a rotating local log without logging private-key bytes or document contents.

## 18. Database Design

`data/signsecure.db` contains:

**signatures:** `id`, `file_name`, `file_size`, `sha256`, `signature_file`, `algorithm`, `hash_algorithm`, `key_size`, `key_fingerprint`, `created_at`, optional `signing_location_json`, `last_verified_at`, and `last_verification_status`.

**verification_history:** `id`, `signature_id` (nullable for imported signatures), `file_name`, `signed_file_name`, `file_size`, `current_hash`, `signed_hash`, `result`, `verified_at`, `key_size`, `signature_created_at`, `explanation`, optional `signing_location_json`, and optional `verification_location_json`.

Foreign keys preserve history safely if a signature record is removed in a future extension. Indexes support recent-history queries.

## 19. API Design

The REST-style local API includes `/api/health`, `/api/dashboard/stats`, `/api/hash`, `/api/keys/status`, `/api/keys/generate`, `/api/keys/public`, `/api/sign`, `/api/verify`, `/api/history`, `/api/history/<id>`, and `/api/reports/generate`. Upload endpoints use multipart form data; signing and verification accept an optional JSON `location` form field. Responses include a `success` indicator; errors use appropriate 4xx or 5xx status codes and friendly JSON error messages.

## 20. Signature File Format

Each `.sig` file is UTF-8 JSON containing version, a generated local signature ID, descriptive filename and size, SHA-256 digest, RSA-PSS/SHA-256/RSA-2048 identifiers, public-key fingerprint, base64 signature, creation timestamp, and optional browser-reported signing coordinates. Fields, timestamp syntax, digest format, declared algorithms, and 256-byte RSA signature length are checked. Filename, size, timestamp, and location are not cryptographically signed metadata; the RSA signature authenticates the digest.

For PDFs, the transparent barcode appears above the name/date/location text in the embedded signature block on the final page. It encodes the signer name and a certificate fingerprint prefix; it does not provide a live verification result. The block is covered by the PDF digital signature, so the PDF reader can detect subsequent changes. The original PDF is left unchanged, and previously signed official PDFs should not be modified.

Geolocation is collected only after the user starts signing or verification and the browser grants permission. Coordinates and the device-reported accuracy can be inaccurate or spoofed; they are descriptive audit metadata, not proof of a physical location. Browsers may require a secure HTTPS connection (localhost is treated as secure).

## 21. Frontend Design

The interface has a sidebar and dashboard cards for signing, verification, key management, history, reports, and project information. JavaScript uses native `fetch`, `FormData`, and DOM APIs. Status badges, toasts, a confirmation dialog, loading indicators, empty states, keyboard focus, and responsive tables communicate operation status. Theme preference is stored in browser local storage.

## 22. Testing

The `unittest` suite checks known SHA-256 output, key generation/loading, RSA-PSS signing and verification, changed-document detection, invalid signatures, missing public/private key handling, history updates, and malformed signature metadata. Tests use temporary directories so they do not write test keys to the project folders.

## 23. Test Cases

| Test | Input/condition | Expected result |
|---|---|---|
| SHA-256 | known bytes | Digest matches Python `hashlib` |
| Key generation | no key files | RSA-2048 pair is saved and reloadable |
| Sign and verify | original file and matching `.sig` | valid and hash match true |
| Tamper detection | altered document with original `.sig` | invalid, hash match false |
| Invalid signature | modified signature bytes | handled invalid result |
| Missing key | sign/verify without key material | friendly error response |
| Corrupt metadata | required field removed | handled 400 error |
| History | completed verification | result stored in SQLite |
| Report | verification ID | JSON and text files saved |

## 24. Results

On the original document, an intact signature should verify and the current and signed SHA-256 digests should match. After changing the document, verification should return invalid and show `Hash match: NO`. The result does not assert why the digest differs: the uploaded document could have changed or could be another file.

## 25. Screenshots Placeholder

Insert screenshots from a running application in this section for final academic submission: Dashboard, successful signing, valid verification, invalid/tampered verification, key management, history, and report output.

## 26. Security Considerations

The private key is local, excluded from the source package, omitted from the database, and never returned to the frontend. It is stored as an unencrypted PEM for this educational version; operating-system permission restrictions are attempted where available. Do not expose the local server to a network. Protect device access and maintain secure key backups. The application does not provide certificates, trusted timestamps, password protection, or identity proof.

## 27. Limitations

Only one active key pair is configured. Replacing it prevents verification with that new key of earlier signatures, unless the old public key is restored. Signature descriptive metadata is not signed. Private-key encryption, accounts, certificate authority support, trusted timestamping, and formal compliance are outside the project scope.

## 28. Future Enhancements

Potential extensions include password-encrypted private-key files using a well-supported password-based encryption primitive, key versioning and archived public keys, signing a canonical metadata envelope, trusted timestamps, certificate validation, role-based local profiles, and independent security review.

## 29. Conclusion

SignSecure demonstrates a complete local digital-signature workflow with established cryptographic library primitives. It shows how SHA-256, RSA-PSS, key management, database records, and a responsive user interface can work together to detect content changes. The result is suitable as a BE/AIML Data Security and Privacy project demonstration, subject to the stated identity and key-storage limitations.

## 30. References

1. National Institute of Standards and Technology, *FIPS PUB 180-4: Secure Hash Standard (SHS)*.
2. National Institute of Standards and Technology, *FIPS PUB 186-5: Digital Signature Standard (DSS)*.
3. RFC 8017, *PKCS #1: RSA Cryptography Specifications Version 2.2*.
4. Python Software Foundation, Python standard-library documentation: `hashlib`, `sqlite3`, `pathlib`, and `unittest`.
5. The `cryptography` project documentation, RSA signatures and serialization.
6. Pallets Projects, Flask documentation.

## Appendix A: Viva Questions

See the 24 questions and concise answers in `README.md`. Topics include digital signatures, RSA, SHA-256, hashing versus encryption, RSA-PSS, integrity, authentication, non-repudiation, tampering, key loss, project limitations, and future work.
