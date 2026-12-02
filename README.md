# SignSecure — Secure Digital Signature System

**RSA-2048 + RSA-PSS + SHA-256** · Data Security and Privacy academic project

SignSecure is an offline-first local web application for creating and verifying document signatures. It demonstrates file integrity, key-based authentication, and tamper detection. The application binds only to `127.0.0.1`; documents are processed locally and are never sent to a cloud service.

## Project overview

The signer streams a selected file through SHA-256, signs the resulting 32-byte digest with RSA-PSS, and saves a JSON-based `.sig` file. Verification recomputes the document digest, validates the recorded digest's RSA-PSS signature with the local public key, and compares the two digests. A mismatch is reported without claiming the exact cause: the document may have changed or may be a different file.

## Features

- RSA-2048 key-pair generation and public-key export.
- RSA-PSS signatures using MGF1-SHA-256 and maximum salt length.
- Streaming SHA-256 for files up to 50 MB.
- Structured and validated JSON `.sig` files.
- Post-signing downloads for both the unchanged document and its detached `.sig` file.
- Visible PDF signature block with a transparent Code 128 barcode above the signer details on the same page.
- Local SQLite signature and verification history with search and filters.
- Tamper detection with current and signed hash comparison.
- In-app verification report preview with JSON and text downloads.
- Optional browser-reported coordinates and accuracy for signing and verification.
- Responsive dashboard, light/dark themes, status feedback, and accessible controls.
- No machine learning, cloud storage, external APIs, or frontend framework.

## Technology stack
Python 3.10 or later, Flask, `cryptography`, `pypdf`, `reportlab`, SQLite, Python `hashlib`, HTML5, CSS3, and vanilla JavaScript modules. Flask-CORS is not used because the frontend and API share the same local origin.

## Project structure

```text
Digital_Signature_System/
├── run.py
├── requirements.txt
├── README.md
├── PROJECT_DOCUMENTATION.md
├── PRESENTATION_CONTENT.md
├── .gitignore
├── backend/
│   ├── __init__.py
│   ├── config.py
│   ├── database.py
│   ├── crypto/{__init__.py,key_manager.py,hashing.py,signer.py,verifier.py}
│   ├── routes/{__init__.py,common.py,keys.py,signing.py,verification.py,history.py,reports.py}
│   └── utils/{__init__.py,file_utils.py,validators.py,geolocation.py,pdf_signature.py}
├── frontend/
│   ├── index.html
│   ├── css/{style.css,responsive.css}
│   └── js/{app.js,api.js,state.js,ui.js,location.js,dashboard.js,signing.js,verification.js,history.js,reports.js,keys.js}
├── data/.gitkeep
├── keys/.gitkeep
├── signatures/.gitkeep
├── reports/.gitkeep
├── uploads/.gitkeep
├── test_files/sample.txt
└── tests/{__init__.py,test_hashing.py,test_keys.py,test_signing.py,test_verification.py}
```

Runtime database, logs, keys, signatures, reports, and temporary upload files are created locally. Private keys, database files, signatures, reports, uploads, virtual environments, and Python caches are excluded by `.gitignore`.

## Installation

Windows PowerShell or Command Prompt:

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

## Run

```bash
python run.py
```

Open the local address shown in the terminal: **http://127.0.0.1:3000**. Stop the server with `Ctrl+C`.
python run.py
## Trusted signatures in third-party PDF readers

By default, SignSecure creates a self-signed certificate for an embedded PDF signature. PDF readers can check that signature's math and whether the PDF changed, but they may show the signer as unknown until the certificate is trusted. For a certificate issued by a certificate authority (CA), set these environment variables in the same PowerShell window before starting SignSecure:

```powershell
$env:SIGNSECURE_PDF_P12_PATH = "C:\path\to\your-signing-certificate.p12"
$p12Secret = Read-Host "Certificate password" -AsSecureString
$env:SIGNSECURE_PDF_P12_PASSWORD = [System.Net.NetworkCredential]::new("", $p12Secret).Password
# Optional, only if the P12/PFX does not contain the intermediate certificate chain:
$env:SIGNSECURE_PDF_CA_CHAIN_PATH = "C:\path\to\issuer-chain.pem"
try { python run.py } finally { Remove-Item Env:SIGNSECURE_PDF_P12_PASSWORD }
```

The PDF signature will use the certificate's subject name and include the configured chain. Keep the P12/PFX and password on the signing computer; never commit them or send the private key to SignSecure's frontend. Restart the app after changing the environment variables. The receiving PDF reader must trust the issuing CA (and have a valid certificate chain) to show the identity as trusted automatically; embedding a certificate cannot make an untrusted CA trusted. Adobe documents its certificate trust requirements [here](https://helpx.adobe.com/acrobat/desktop/e-sign-documents/manage-digital-signatures/set-certificate-trust.html). The `.sig` sidecar remains a SignSecure-specific signature and is not the embedded PDF signature shown by other PDF readers.

## How to use

1. Open **Key Management** and select **Generate New Key Pair**. Confirm the warning if replacing existing keys.
2. Select a document from the dashboard or **Sign Document** page. The app displays its SHA-256 digest.
3. Select **Sign Document**. For a PDF, enable the visible signature option. SignSecure places a transparent Code 128 barcode above the signer name, date, and location in a signature block on the last page, then embeds the PDF signature. The barcode encodes the signer name and certificate fingerprint; it does not give a live verification result. Download the signed PDF to check the embedded signature in a PDF reader; the `.sig` file is for SignSecure verification. The selected original remains unchanged. If allowed, the browser records its coordinates and reported accuracy with the signing event.
4. Open **Verify Signature**. Choose the current document and its matching `.sig` file, then select **Verify Signature**. If allowed, the browser records its coordinates and reported accuracy for that check.
5. Confirm the green **SIGNATURE VALID** result and matching signed/current SHA-256 values.
6. Change the document content and select it again, keeping the same `.sig` file.
7. Verify again. The app shows **SIGNATURE INVALID**, `Hash match: NO`, and both digests. It explains that the file may have changed or may be a different document.
8. Select **Open report** on the verification result, or **Report** beside a verified signature in **Signature History**. The report opens in the app's **Reports** page; use its buttons to download JSON or plain text copies.

The included `test_files/sample.txt` is provided for this demonstration. To make the second check, edit the sample, save it, and verify again.

## Security explanation

- **RSA** is public-key cryptography. A private key signs; a corresponding public key verifies.
- **SHA-256** maps file contents to a 256-bit digest. The code reads files in chunks, so it does not load an entire file into memory.
- **RSA-PSS** is a randomized RSA signature padding scheme. SignSecure uses MGF1 with SHA-256 and the maximum permitted PSS salt length.
- **Signing scheme:** `cryptography` signs a 32-byte SHA-256 digest using `utils.Prehashed(SHA256)`. Verification uses the same prehashed scheme; the file is hashed exactly once.
- **Integrity:** verification succeeds only if the current file digest matches the digest authenticated by the signature.
- **Authentication:** success shows that the signature validates under the public key configured locally. It does not establish a real-world identity by itself.
- **Non-repudiation:** digital signatures can support evidence of origin when key ownership and custody are established. This educational local app does not provide identity certification, trusted timestamps, or legal proof.
- **Key protection:** the private key is stored as a local PKCS#8 PEM without password encryption, is not stored in SQLite, and is never returned to the frontend. File permissions are restricted where the OS permits. Protect the computer and back up keys securely.
- **Metadata:** filename, size, and timestamp in a `.sig` file are descriptive metadata and are not independently signed. The authenticated value is the SHA-256 digest. Do not treat uploaded metadata as trusted identity information.
- **PDF signer barcode:** the transparent Code 128 barcode above the embedded signature encodes the signer name and certificate fingerprint. It does not independently establish identity or report whether a PDF is valid; the PDF reader checks the embedded cryptographic signature. The barcode and visible block are covered by the PDF signature. Do not apply this to a PDF that already has a government or other digital signature.

- **Geolocation:** the app requests browser location only when signing or verifying. If allowed, coordinates and reported accuracy are saved as descriptive audit metadata; no address lookup or external geolocation service is used. Location is not included in the RSA signature and can be inaccurate or altered.

- **Key replacement:** replacing the key pair means the current public key cannot validate signatures from the previous private key. Keep the previous key pair if historical verification is required.

## API overview

All endpoints return JSON except local file downloads. Uploads use `multipart/form-data`; API errors include `success: false` and a friendly `error` message.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health` | Local service health |
| GET | `/api/dashboard/stats` | SQLite dashboard totals |
| POST | `/api/hash` | Stream a file through SHA-256 |
| GET | `/api/keys/status` | Key availability and public fingerprint |
| POST | `/api/keys/generate` | Generate/replace RSA keys (`confirm: true` for replacement) |
| GET | `/api/keys/public` | Return public PEM and fingerprint |
| GET | `/api/keys/public/download` | Download public PEM |
| POST | `/api/sign` | Sign uploaded document and save `.sig` (optional browser `location` form field) |
| GET | `/api/signatures/<filename>` | Download a locally saved `.sig` |
| GET | `/api/signed-documents/<filename>` | Download the PDF with its embedded signature and signer barcode |
| POST | `/api/verify` | Verify document plus `.sig` upload (optional browser `location` form field) |
| GET | `/api/history` | List signatures; optional `?status=valid` or `invalid` |
| GET | `/api/history/<id>` | Read a signature record and recent checks |
| POST | `/api/reports/generate` | Save JSON and text report (`verification_id`) |

## Tests

Run the automated `unittest` suite from the project directory:

```bash
python -m unittest discover -s tests -v
```

It covers streaming SHA-256, RSA key generation, RSA-PSS signing, valid verification, modified-file detection, invalid signatures, missing keys, and malformed signature metadata. Tests use temporary directories and do not create keys or database records in the source project.

## Limitations and future work

The local private key is not password-encrypted. Signatures authenticate file bytes, not descriptive `.sig` metadata. A single active key pair is configured; historical signatures need their original public keys. Possible future work includes encrypted private-key storage with a password-derived key, key versioning, signing authenticated metadata, and a trusted timestamp or certificate authority when an online trust model is explicitly required.

## Viva questions and answers

1. **What is a digital signature?** A cryptographic value created with a private key and verified with its matching public key; it helps check integrity and key-based authenticity.
2. **What is RSA?** A public-key cryptosystem based on the difficulty of factoring a large composite integer.
3. **What is SHA-256?** A standardized hash function that produces a 256-bit digest.
4. **What is hashing?** A one-way mapping from input data of arbitrary length to a fixed-length digest.
5. **What is encryption?** A reversible transformation using a key to conceal information from unauthorized readers.
6. **How do encryption and hashing differ?** Encryption is designed to be reversed with a key; hashing is not designed to recover its input.
7. **What is a private key?** The secret RSA key used to produce signatures; it must remain under the owner's control.
8. **What is a public key?** The shareable matching key used to verify signatures.
9. **What is RSA-PSS?** Probabilistic Signature Scheme padding for RSA signatures.
10. **Why use RSA-PSS?** It is a modern randomized RSA signature padding scheme with secure library support.
11. **What is digital integrity?** Confidence that data has not changed since a trusted digest was signed.
12. **What is authentication here?** Verification that a signature validates under a configured public key; identity still depends on trusted key ownership.
13. **What is non-repudiation?** A security property that can help prevent a signer from credibly denying a signature when identity, key custody, and process are trusted.
14. **What happens if a document changes?** Its SHA-256 digest is expected to differ and verification reports invalid.
15. **Why should a private key not be shared?** Anyone holding it can create signatures that verify under the associated public key.
16. **What happens if the private key is lost?** New signatures cannot be made with it; a backup is needed to restore it. Existing signatures may still be checked with the corresponding public key.
17. **Why use SHA-256?** It is a widely implemented modern hash with a 256-bit output and API support in the cryptography library.
18. **Why is machine learning not required?** Signing and verifying are deterministic cryptographic operations; a trained model adds no needed security property.
19. **What are the project limitations?** The key is unencrypted, identity is not certified, timestamps are local, metadata is not signed, and only the current key pair is configured.
20. **How could this project be improved?** Add encrypted key custody, historical public-key management, authenticated metadata, trusted timestamps, and usability/security review.
21. **Does a hash encrypt a file?** No. A hash is not encryption and does not hide file contents.
22. **Why stream large files?** Chunked hashing limits memory use as file size grows.
23. **What does `Prehashed` mean here?** The code supplies the SHA-256 digest directly to the signing primitive and tells the library it has already been hashed.
24. **Does a valid signature prove a person's identity?** No, not without a trusted method to bind that public key to that person.
