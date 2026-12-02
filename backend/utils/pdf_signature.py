"""Create a visible, embedded PDF digital signature on the last page."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unicodedata

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID
from pypdf import PdfReader

from ..crypto.key_manager import load_private_key


def _write_signer_barcode_pdf(destination, value, width, height):
    """Create a transparent PDF overlay containing a printable Code 128 barcode."""
    try:
        from reportlab.graphics.barcode import code128
        from reportlab.pdfgen import canvas
    except ImportError as error:
        raise ValueError("PDF barcode support is missing. Install the packages from requirements.txt and restart SignSecure.") from error

    barcode = code128.Code128(
        value,
        barWidth=0.54,
        barHeight=32,
        humanReadable=False,
        quiet=True,
        lquiet=8,
        rquiet=8,
    )
    max_width = width - 20
    barcode_width = barcode.width
    horizontal_scale = min(1.0, max_width / barcode_width)

    overlay = canvas.Canvas(str(destination), pagesize=(width, height), pageCompression=1)
    overlay.saveState()
    overlay.translate((width - barcode_width * horizontal_scale) / 2, height - 50)
    overlay.scale(horizontal_scale, 1)
    barcode.drawOn(overlay, 0, 0)
    overlay.restoreState()
    overlay.showPage()
    overlay.save()


def _load_configured_certificate(p12_path, p12_password, ca_chain_path, signers):
    """Load a locally configured PKCS#12 signer and its public certificate."""
    if not p12_path:
        return None

    p12_file = Path(p12_path).expanduser()
    if not p12_file.is_file():
        raise ValueError("The configured PDF signing certificate file was not found.")
    chain_files = []
    if ca_chain_path:
        chain_file = Path(ca_chain_path).expanduser()
        if not chain_file.is_file():
            raise ValueError("The configured CA certificate chain file was not found.")
        chain_files.append(str(chain_file))

    passphrase = p12_password.encode("utf-8") if p12_password is not None else None
    try:
        private_key, certificate, _additional_certificates = pkcs12.load_key_and_certificates(
            p12_file.read_bytes(), passphrase
        )
    except Exception as error:
        raise ValueError("Could not open the configured PDF signing certificate. Check its password and file format.") from error
    if private_key is None or certificate is None:
        raise ValueError("The configured PKCS#12 file must contain both a private key and its certificate.")
    private_public_key = private_key.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    certificate_public_key = certificate.public_key().public_bytes(
        serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    if private_public_key != certificate_public_key:
        raise ValueError("The configured PDF signing certificate does not match its private key.")

    now = datetime.now(timezone.utc)
    if now < certificate.not_valid_before_utc or now > certificate.not_valid_after_utc:
        raise ValueError("The configured PDF signing certificate is outside its validity period.")

    pdf_signer = signers.SimpleSigner.load_pkcs12(
        str(p12_file),
        ca_chain_files=chain_files or None,
        passphrase=passphrase,
    )
    if pdf_signer is None:
        raise ValueError("The configured PDF signing certificate could not be loaded by the PDF signer.")

    common_names = certificate.subject.get_attributes_for_oid(NameOID.COMMON_NAME)
    certificate_name = common_names[0].value if common_names else certificate.subject.rfc4514_string()
    return {
        "signer": pdf_signer,
        "certificate": certificate,
        "signer_name": certificate_name,
        "certificate_fingerprint": certificate.fingerprint(hashes.SHA256()).hex(),
        "certificate_type": "self-signed" if certificate.issuer == certificate.subject else "configured-certificate",
    }


def sign_pdf_with_visible_signature(
    source_path, destination_path, private_key_path, signer_name, field_name, signing_location=None,
    p12_path=None, p12_password=None, ca_chain_path=None,
):
    """Add a visible PDF signature field and return signer certificate details."""
    try:
        from pyhanko.pdf_utils.incremental_writer import IncrementalPdfFileWriter
        from pyhanko.pdf_utils import content, layout
        from pyhanko.sign import fields, signers
        from pyhanko import stamp
    except ImportError as error:
        raise ValueError("Embedded PDF signing support is missing. Install requirements.txt and restart SignSecure.") from error

    try:
        reader = PdfReader(str(source_path))
        if reader.is_encrypted:
            raise ValueError("The selected PDF is encrypted; unlock it before signing.")
        if not reader.pages:
            raise ValueError("The selected PDF has no pages.")
        page = reader.pages[-1]
        left, bottom = float(page.mediabox.left), float(page.mediabox.bottom)
        right, top = float(page.mediabox.right), float(page.mediabox.top)
    except ValueError:
        raise
    except Exception as error:
        raise ValueError("The selected PDF could not be read for signing.") from error

    box_width, box_height, margin = 340.0, 112.0, 24.0
    if right - left < box_width + margin * 2 or top - bottom < box_height + margin * 2:
        raise ValueError("The last PDF page is too small for the barcode and visible signature block.")
    box = (right - margin - box_width, bottom + margin, right - margin, bottom + margin + box_height)

    if signing_location:
        location_text = (
            f"Lat {signing_location['latitude']:.6f}, "
            f"Lon {signing_location['longitude']:.6f}"
        )
        accuracy = signing_location.get("accuracy_m")
        if accuracy is not None:
            location_text += f" (accuracy ±{accuracy:.0f} m)"
    else:
        location_text = "Not captured"

    with TemporaryDirectory(prefix="signsecure-cert-") as temporary_directory:
        certificate_path = Path(temporary_directory) / "signer-cert.pem"
        destination = Path(destination_path)
        try:
            configured_certificate = _load_configured_certificate(
                p12_path, p12_password, ca_chain_path, signers
            )
            if configured_certificate:
                cms_signer = configured_certificate["signer"]
                certificate = configured_certificate["certificate"]
                displayed_signer_name = configured_certificate["signer_name"]
                certificate_fingerprint = configured_certificate["certificate_fingerprint"]
                certificate_type = configured_certificate["certificate_type"]
            else:
                private_key = load_private_key(private_key_path)
                now = datetime.now(timezone.utc)
                subject = x509.Name([
                    x509.NameAttribute(NameOID.COMMON_NAME, signer_name),
                    x509.NameAttribute(NameOID.ORGANIZATION_NAME, "SignSecure Local"),
                ])
                certificate = (
                    x509.CertificateBuilder()
                    .subject_name(subject)
                    .issuer_name(subject)
                    .public_key(private_key.public_key())
                    .serial_number(x509.random_serial_number())
                    .not_valid_before(now - timedelta(minutes=5))
                    .not_valid_after(now + timedelta(days=3650))
                    .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                    .add_extension(
                        x509.KeyUsage(
                            digital_signature=True, content_commitment=True, key_encipherment=False,
                            data_encipherment=False, key_agreement=False, key_cert_sign=False,
                            crl_sign=False, encipher_only=None, decipher_only=None,
                        ),
                        critical=True,
                    )
                    .sign(private_key, hashes.SHA256())
                )
                certificate_path.write_bytes(certificate.public_bytes(serialization.Encoding.PEM))
                cms_signer = signers.SimpleSigner.load(str(private_key_path), str(certificate_path))
                displayed_signer_name = signer_name
                certificate_fingerprint = certificate.fingerprint(hashes.SHA256()).hex()
                certificate_type = "self-signed"
            barcode_name = unicodedata.normalize("NFKD", displayed_signer_name).encode("ascii", "ignore").decode()[:32]
            barcode_payload = f"Name:{barcode_name or 'Signer'}|Cert:{certificate_fingerprint[:12]}"
            barcode_path = Path(temporary_directory) / "signer-barcode.pdf"
            _write_signer_barcode_pdf(barcode_path, barcode_payload, box_width, box_height)
            pdf_signer = signers.PdfSigner(
                signers.PdfSignatureMetadata(
                    field_name=field_name,
                    md_algorithm="sha256",
                    name=displayed_signer_name,
                    location=location_text,
                ),
                signer=cms_signer,
                stamp_style=stamp.TextStampStyle(
                    background=content.ImportedPdfPage(str(barcode_path)),
                    background_opacity=1,
                    background_layout=layout.SimpleBoxLayoutRule(
                        x_align=layout.AxisAlignment.ALIGN_MID,
                        y_align=layout.AxisAlignment.ALIGN_MID,
                        margins=layout.Margins.uniform(0),
                    ),
                    inner_content_layout=layout.SimpleBoxLayoutRule(
                        x_align=layout.AxisAlignment.ALIGN_MID,
                        y_align=layout.AxisAlignment.ALIGN_MIN,
                        margins=layout.Margins(left=8, right=8, top=8, bottom=8),
                    ),
                    stamp_text="Digitally signed by %(signer)s\nDate: %(ts)s\nLocation: %(location)s",
                ),
                new_field_spec=fields.SigFieldSpec(field_name, on_page=-1, box=box),
            )
            with destination.open("xb") as output, Path(source_path).open("rb") as source:
                writer = IncrementalPdfFileWriter(source)
                pdf_signer.sign_pdf(
                    writer,
                    output=output,
                    appearance_text_params={
                        "location": location_text,
                        "signer": displayed_signer_name,
                    },
                )
        except ValueError:
            destination.unlink(missing_ok=True)
            raise
        except Exception as error:
            destination.unlink(missing_ok=True)
            raise ValueError("The PDF could not be digitally signed. It may contain unsupported restrictions or signature fields.") from error

    return {
        "certificate_fingerprint": certificate_fingerprint,
        "signer_name": displayed_signer_name,
        "certificate_type": certificate_type,
    }
