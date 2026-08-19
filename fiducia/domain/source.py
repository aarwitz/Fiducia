"""Immutable source evidence and extracted-record lineage."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from pathlib import PurePosixPath, PureWindowsPath

from .common import DomainValidationError, RecordMetadata


SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


@dataclass(frozen=True, slots=True)
class SourceDocument:
    meta: RecordMetadata
    original_filename: str
    content_sha256: str
    mime_type: str
    page_count: int | None
    institution: str | None
    document_type: str
    statement_from: date | None
    statement_through: date | None
    custody_account_claim: str | None
    importer_id: str
    importer_version: str
    parser_id: str
    parser_version: str
    storage_reference: str
    correction_of_revision_id: str | None = None

    def __post_init__(self) -> None:
        if not SHA256_RE.fullmatch(self.content_sha256):
            raise DomainValidationError("Source content_sha256 must be a lowercase SHA-256 digest.")
        if not self.original_filename or self.original_filename in {".", ".."}:
            raise DomainValidationError("Source original_filename is required.")
        if "/" in self.original_filename or "\\" in self.original_filename:
            raise DomainValidationError("Source original_filename must not contain a local path.")
        if not self.importer_id or not self.importer_version or not self.parser_id or not self.parser_version:
            raise DomainValidationError("Importer and parser identity/version are required.")
        windows_reference = PureWindowsPath(self.storage_reference)
        posix_reference = PurePosixPath(self.storage_reference)
        if (
            not self.storage_reference.strip()
            or windows_reference.drive
            or windows_reference.is_absolute()
            or posix_reference.is_absolute()
            or ".." in windows_reference.parts
            or ".." in posix_reference.parts
        ):
            raise DomainValidationError("Source storage references must be repository-relative or vault-relative.")


@dataclass(frozen=True, slots=True)
class ExtractedRecord:
    meta: RecordMetadata
    source_document_id: str
    raw_record_pointer: str
    raw_fields_json: str
    normalized_candidates_json: str
    parser_confidence: str
    warnings: tuple[str, ...]
    correction_of_revision_id: str | None = None

    def __post_init__(self) -> None:
        if not self.raw_record_pointer.startswith("/"):
            raise DomainValidationError("Raw record pointers must be JSON pointers beginning with '/'.")
        if self.parser_confidence not in {"EXACT", "REVIEWED", "AMBIGUOUS", "UNSUPPORTED"}:
            raise DomainValidationError("Unknown parser confidence class.")
