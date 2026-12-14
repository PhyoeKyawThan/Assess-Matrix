from __future__ import annotations

import hashlib
import socket
import struct
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import UploadedFile
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import APIException, ValidationError

from .models import PrivateFile

MAX_FILE_SIZE = 10 * 1024 * 1024
FILE_TYPES = {
    ".pdf": ("application/pdf", b"%PDF-"),
    ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
    ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
}


class UploadTooLarge(APIException):
    status_code = 413
    default_detail = "Each file must be at most 10 MiB."


class UnsupportedFile(APIException):
    status_code = 415
    default_detail = "Upload a valid PDF, JPEG or PNG file."


class MediaUnavailable(APIException):
    status_code = 503
    default_detail = "Private storage or upload scanning is temporarily unavailable."


@dataclass(frozen=True)
class CheckedUpload:
    name: str
    data: bytes
    content_type: str
    sha256: str


def check_upload(file: UploadedFile[Any]) -> CheckedUpload:
    if file.size is not None and file.size > MAX_FILE_SIZE:
        raise UploadTooLarge()
    name = Path(file.name or "").name
    file_type = FILE_TYPES.get(Path(name).suffix.lower())
    data = file.read(MAX_FILE_SIZE + 1)
    if len(data) > MAX_FILE_SIZE:
        raise UploadTooLarge()
    if file_type is None or not data.startswith(file_type[1]) or any(ord(ch) < 32 for ch in name):
        raise UnsupportedFile()
    return CheckedUpload(name, data, file_type[0], hashlib.sha256(data).hexdigest())


def scan(upload: CheckedUpload) -> None:
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
            connection.settimeout(10)
            connection.connect(settings.MEDIA_SCANNER_SOCKET)
            connection.sendall(b"zINSTREAM\0")
            for offset in range(0, len(upload.data), 65536):
                chunk = upload.data[offset : offset + 65536]
                connection.sendall(struct.pack("!I", len(chunk)) + chunk)
            connection.sendall(b"\0\0\0\0")
            response = bytearray()
            while not response.endswith(b"\0") and len(response) < 4096:
                chunk = connection.recv(4096 - len(response))
                if not chunk:
                    break
                response.extend(chunk)
    except OSError as exc:
        raise MediaUnavailable() from exc
    if response.endswith(b" FOUND\0"):
        raise ValidationError({"files": "A file failed upload screening."})
    if response != b"stream: OK\0":
        raise MediaUnavailable()


class UploadBatch:
    def __init__(self) -> None:
        self.paths: list[str] = []

    def save(self, file: CheckedUpload) -> PrivateFile:
        try:
            path = default_storage.save(f"private/{uuid4().hex}", ContentFile(file.data))
        except OSError as exc:
            raise MediaUnavailable() from exc
        self.paths.append(path)
        return PrivateFile.objects.create(
            storage_key=path,
            name=file.name,
            size=len(file.data),
            content_type=file.content_type,
            sha256=file.sha256,
            scanned_at=timezone.now(),
        )


@contextmanager
def atomic_upload() -> Iterator[UploadBatch]:
    batch = UploadBatch()
    try:
        with transaction.atomic(durable=True):
            yield batch
    except Exception:
        for path in batch.paths:
            default_storage.delete(path)
        raise
