"""Upload validation (master prompt §12 & §22): size, type by file SIGNATURE (not the
name or the browser's content type), active-content checks, optional ClamAV scan."""
from __future__ import annotations

import io
import re
import socket
import struct
import zipfile
from dataclasses import dataclass

from app.core.config import get_settings
from app.i18n import tx


class UploadRejected(Exception):
    pass


@dataclass
class CheckedFile:
    kind: str           # pdf | docx | txt | jpeg | png
    content_type: str
    suffix: str
    scan_status: str    # clean | not_scanned


_ACTIVE_PDF = re.compile(rb"/(JavaScript|JS|Launch|EmbeddedFile|RichMedia|XFA|AcroForm)\b")
_MACRO_PARTS = ("word/vbaProject.bin", "word/activeX", "word/embeddings")


def content_disposition(disposition: str, name: str) -> str:
    """A Content-Disposition header that works for any file name (Amharic and Arabic too).

    Headers may only hold Latin-1, so non-English names go in the RFC 6266 / RFC 5987 `filename*` form, with a
    plain ASCII fallback for old browsers. Quotes, backslashes and line breaks never reach the header."""
    from urllib.parse import quote

    clean = re.sub(r'[\x00-\x1f\x7f"\\]', "", name).strip() or "download"
    ascii_name = re.sub(r"[^A-Za-z0-9.\- _()]", "_", clean).strip() or "download"
    return f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(clean, safe='')}"


def safe_display_name(name: str) -> str:
    """Keep a short, harmless display name; storage uses random keys anyway."""
    base = re.split(r"[\\/]", name or "")[-1]
    base = re.sub(r"[^\w.\- ()ሀ-፿؀-ۿ]", "_", base).strip(" .") or "upload"
    return base[:120]


def detect(data: bytes, *, allow_images: bool = False, allow_text: bool = True) -> CheckedFile:
    if data.startswith(b"\xff\xd8\xff") or data.startswith(b"\x89PNG\r\n\x1a\n"):
        if not allow_images:
            raise UploadRejected("Unsupported file type. Please upload a PDF, Word (.docx) or UTF-8 text file.")
        return CheckedFile("jpeg", "image/jpeg", ".jpg", "not_scanned") if data[:1] == b"\xff" else CheckedFile("png", "image/png", ".png", "not_scanned")
    if data.startswith(b"%PDF-"):
        return CheckedFile("pdf", "application/pdf", ".pdf", "not_scanned")
    if data.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                names = z.namelist()
                if "word/document.xml" not in names or "[Content_Types].xml" not in names:
                    raise UploadRejected("Only Word .docx files are accepted, not other ZIP files.")
                if any(n.startswith(_MACRO_PARTS) for n in names):
                    raise UploadRejected("The Word file contains macros or embedded objects. Please save it as a plain .docx.")
                if sum(i.file_size for i in z.infolist()) > 300 * 1024 * 1024:
                    raise UploadRejected("The Word file is too large when unpacked.")
        except zipfile.BadZipFile:
            raise UploadRejected("The file is damaged.") from None
        return CheckedFile("docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", ".docx", "not_scanned")
    if not allow_text:
        raise UploadRejected("Unsupported file type. Please upload a PDF, JPG or PNG file.")
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise UploadRejected("Unsupported file type. Please upload a PDF, Word (.docx) or UTF-8 text file.") from None
    if "\x00" in text:
        raise UploadRejected("Unsupported file type.")
    return CheckedFile("txt", "text/plain; charset=utf-8", ".txt", "not_scanned")


def check_pdf_active_content(data: bytes) -> None:
    from pypdf import PdfReader

    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception:  # noqa: BLE001 - any parse failure means we cannot trust it
        raise UploadRejected("The PDF could not be read. It may be damaged.") from None
    if reader.is_encrypted:
        raise UploadRejected("The PDF is password-protected. Please upload an unprotected copy.")
    if _ACTIVE_PDF.search(data):
        raise UploadRejected("The PDF contains scripts, forms, attachments or other active content, which we do not accept.")


def clamav_scan(data: bytes) -> str | None:
    """Return None if clean, a signature name if infected. Raises OSError if clamd is unreachable."""
    s = get_settings()
    with socket.create_connection((s.clamav_host, s.clamav_port), timeout=30) as sock:
        sock.sendall(b"zINSTREAM\0")
        for i in range(0, len(data), 64 * 1024):
            chunk = data[i : i + 64 * 1024]
            sock.sendall(struct.pack("!L", len(chunk)) + chunk)
        sock.sendall(struct.pack("!L", 0))
        reply = sock.recv(4096).decode("utf-8", "replace").strip("\0 \n")
    if reply.endswith("OK"):
        return None
    if "FOUND" in reply:
        return reply.split(":", 1)[-1].replace("FOUND", "").strip()
    raise OSError(f"unexpected clamd reply: {reply[:80]}")


def validate_upload(data: bytes, *, allow_images: bool = False, allow_text: bool = True, max_mb: int | None = None,
                    known_type: tuple[str, str] | None = None) -> CheckedFile:
    """known_type = (content type, suffix) when the caller already checked the format (videos); it is still size-checked and scanned."""
    settings = get_settings()
    if not data:
        raise UploadRejected("The file is empty.")
    limit = max_mb or settings.max_upload_mb
    if len(data) > limit * 1024 * 1024:
        raise UploadRejected(tx("The file is larger than {n} MB.", n=limit))
    checked = CheckedFile(known_type[0].split("/")[0], known_type[0], known_type[1], "not_scanned") if known_type else detect(data, allow_images=allow_images, allow_text=allow_text)
    if checked.kind == "pdf":
        check_pdf_active_content(data)
    if settings.clamav_host:
        try:
            found = clamav_scan(data)
        except OSError:
            if settings.require_malware_scan:
                raise UploadRejected("The virus scanner is not available. Please try again later.") from None
        else:
            if found:
                raise UploadRejected("The file was blocked by the virus scanner.")
            checked.scan_status = "clean"
    elif settings.require_malware_scan:
        raise UploadRejected("Uploads are disabled until a virus scanner is configured.")
    return checked
