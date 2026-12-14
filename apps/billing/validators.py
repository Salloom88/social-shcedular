"""Upload validation for bank-transfer proof-of-payment files."""

from apps.media_library.validators import ALLOWED_MIME_TYPES, sniff_mime, storage_filename

# Proof of a bank transfer is a screenshot/photo or a bank-issued PDF receipt
# — never video, so this is its own small allowlist rather than
# apps.media_library's full ALL_ALLOWED_MIMES.
_ALLOWED_PROOF_MIMES = set(ALLOWED_MIME_TYPES["image"]) | set(ALLOWED_MIME_TYPES["document"])

MAX_PROOF_FILE_SIZE = 10 * 1024 * 1024  # 10MB


def proof_upload_name(uploaded_file):
    """The name to store a transfer-proof upload under, or None if it's not an allowed type.

    Decides by the sniffed bytes rather than the client's Content-Type, and
    renames to the extension those bytes justify — same reasoning as
    apps.media_library.validators.image_upload_name: this upload skips the
    full create_asset validation pipeline.
    """
    if uploaded_file.size > MAX_PROOF_FILE_SIZE:
        return None
    sniffed = sniff_mime(uploaded_file)
    if sniffed not in _ALLOWED_PROOF_MIMES:
        return None
    return storage_filename(uploaded_file.name, sniffed)
