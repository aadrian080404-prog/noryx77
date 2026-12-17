"""Encrypted storage boundary for sensitive NORYX7 records.

The store persists authenticated ciphertext only. The optional SQLite backend
stores envelope metadata and ciphertext; key material remains in the caller's
KeyProvider and is never written to this database.
"""
from __future__ import annotations

from dataclasses import dataclass
import sqlite3
from threading import RLock

from .crypto import AuthenticatedCipher, EncryptedEnvelope

from .sqlite_utils import enable_wal


@dataclass(frozen=True)
class StoredCiphertext:
    record_id: str
    envelope: EncryptedEnvelope


class EncryptedRecordStore:
    """Bounded encrypted record store with in-memory or SQLite ciphertext backing."""

    MAX_RECORD_ID_BYTES = 256
    MAX_KEY_ID_BYTES = 256
    MAX_DATABASE_PATH_BYTES = 4096

    def __init__(
        self,
        cipher: AuthenticatedCipher,
        *,
        namespace: str,
        max_records: int = 10_000,
        sqlite_path: str | None = None,
    ):
        if not isinstance(cipher, AuthenticatedCipher):
            raise ValueError("cipher_required")
        if not isinstance(namespace, str) or not namespace.strip():
            raise ValueError("namespace_required")
        if isinstance(max_records, bool) or not isinstance(max_records, int) or max_records < 1:
            raise ValueError("max_records must be a positive integer")
        if len(namespace.encode("utf-8")) > self.MAX_RECORD_ID_BYTES:
            raise ValueError("namespace_too_large")
        if sqlite_path is not None:
            if (
                not isinstance(sqlite_path, str)
                or not sqlite_path.strip()
                or sqlite_path == ":memory:"
                or len(sqlite_path.encode("utf-8")) > self.MAX_DATABASE_PATH_BYTES
            ):
                raise ValueError("durable_sqlite_path_required")
        self.cipher = cipher
        self.namespace = namespace
        self.max_records = max_records
        self._records: dict[str, StoredCiphertext] = {}
        self._lock = RLock()
        self._db: sqlite3.Connection | None = None
        self._closed = False
        if sqlite_path is not None:
            self._db = sqlite3.connect(sqlite_path, check_same_thread=False, isolation_level=None)
            enable_wal(self._db)
            self._db.execute("PRAGMA synchronous=FULL")
            self._db.execute(
                """
                CREATE TABLE IF NOT EXISTS encrypted_records (
                    namespace TEXT NOT NULL,
                    record_id TEXT NOT NULL,
                    key_id TEXT NOT NULL,
                    nonce BLOB NOT NULL,
                    ciphertext BLOB NOT NULL,
                    aad BLOB NOT NULL,
                    version INTEGER NOT NULL,
                    algorithm TEXT NOT NULL,
                    key_version INTEGER,
                    PRIMARY KEY(namespace, record_id)
                )
                """
            )
            columns = {
                row[1] for row in self._db.execute("PRAGMA table_info(encrypted_records)")
            }
            if "key_version" not in columns:
                self._db.execute(
                    "ALTER TABLE encrypted_records ADD COLUMN key_version INTEGER"
                )

    @property
    def persistent(self) -> bool:
        """Whether ciphertext is backed by an open durable SQLite database."""
        return self._db is not None and not self._closed

    @classmethod
    def _valid_id(cls, value: str, limit: int) -> bool:
        if type(value) is not str or not value.strip():
            return False
        try:
            return len(value.encode("utf-8")) <= limit
        except UnicodeEncodeError:
            return False

    def _ensure_open(self) -> None:
        if self._closed:
            raise RuntimeError("encrypted_record_store_closed")

    def _aad(self, record_id: str) -> bytes:
        return f"noryx7/{self.namespace}/v1/{record_id}".encode("utf-8")

    @staticmethod
    def _envelope(row) -> EncryptedEnvelope:
        try:
            if type(row) is not tuple or len(row) not in (6, 7):
                raise ValueError
            key_id, nonce, ciphertext, aad, version, algorithm = row[:6]
            key_version = row[6] if len(row) == 7 else None
            if (
                type(key_id) is not str
                or not key_id.strip()
                or len(key_id.encode("utf-8")) > EncryptedRecordStore.MAX_KEY_ID_BYTES
                or type(nonce) is not bytes
                or type(ciphertext) is not bytes
                or type(aad) is not bytes
                or type(version) is not int
                or type(algorithm) is not str
                or (key_version is not None and type(key_version) is not int)
            ):
                raise ValueError
            envelope = EncryptedEnvelope(
                key_id=key_id, nonce=nonce, ciphertext=ciphertext,
                aad=aad, version=version, algorithm=algorithm,
                key_version=key_version,
            )
            if not envelope.is_well_formed():
                raise ValueError
            return envelope
        except (TypeError, ValueError, UnicodeError):
            raise RuntimeError("persisted_encrypted_record_malformed") from None

    def put(self, record_id: str, plaintext: bytes, *, key_id: str) -> None:
        self._ensure_open()
        if not self._valid_id(record_id, self.MAX_RECORD_ID_BYTES):
            raise ValueError("record_id_required")
        if not isinstance(plaintext, bytes):
            raise TypeError("plaintext_must_be_bytes")
        if not self._valid_id(key_id, self.MAX_KEY_ID_BYTES):
            raise ValueError("key_id_required")
        envelope = self.cipher.encrypt(plaintext, key_id=key_id, aad=self._aad(record_id))
        stored = StoredCiphertext(record_id, envelope)
        with self._lock:
            self._ensure_open()
            if self._db is None:
                if record_id not in self._records and len(self._records) >= self.max_records:
                    raise MemoryError("storage_capacity_exceeded")
                self._records[record_id] = stored
                return

            self._db.execute("BEGIN IMMEDIATE")
            try:
                exists = self._db.execute(
                    "SELECT 1 FROM encrypted_records WHERE namespace=? AND record_id=?",
                    (self.namespace, record_id),
                ).fetchone()
                count = self._db.execute(
                    "SELECT COUNT(*) FROM encrypted_records WHERE namespace=?",
                    (self.namespace,),
                ).fetchone()[0]
                if exists is None and count >= self.max_records:
                    raise MemoryError("storage_capacity_exceeded")
                self._db.execute(
                    """
                    INSERT INTO encrypted_records
                    (namespace, record_id, key_id, nonce, ciphertext, aad, version, algorithm, key_version)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(namespace, record_id) DO UPDATE SET
                        key_id=excluded.key_id,
                        nonce=excluded.nonce,
                        ciphertext=excluded.ciphertext,
                        aad=excluded.aad,
                        version=excluded.version,
                        algorithm=excluded.algorithm,
                        key_version=excluded.key_version
                    """,
                    (self.namespace, record_id, envelope.key_id, envelope.nonce,
                     envelope.ciphertext, envelope.aad, envelope.version, envelope.algorithm,\n                     envelope.key_version),
                )
                self._db.execute("COMMIT")
            except Exception:
                self._db.execute("ROLLBACK")
                raise

    def put_many(self, records: tuple[tuple[str, bytes, str], ...] | list[tuple[str, bytes, str]]) -> None:
        """Encrypt and publish a batch atomically in memory or SQLite."""
        self._ensure_open()
        if type(records) not in (tuple, list) or not records:
            raise ValueError("encrypted_record_batch_required")
        prepared: dict[str, StoredCiphertext] = {}
        for entry in records:
            if type(entry) is not tuple or len(entry) != 3:
                raise ValueError("invalid_encrypted_record_batch_entry")
            record_id, plaintext, key_id = entry
            if not self._valid_id(record_id, self.MAX_RECORD_ID_BYTES):
                raise ValueError("record_id_required")
            if type(plaintext) is not bytes:
                raise TypeError("plaintext_must_be_bytes")
            if not self._valid_id(key_id, self.MAX_KEY_ID_BYTES):
                raise ValueError("key_id_required")
            if record_id in prepared:
                raise ValueError("duplicate_encrypted_record_batch_id")
            envelope = self.cipher.encrypt(
                plaintext, key_id=key_id, aad=self._aad(record_id),
            )
            prepared[record_id] = StoredCiphertext(record_id, envelope)

        with self._lock:
            self._ensure_open()
            if self._db is None:
                additions = sum(record_id not in self._records for record_id in prepared)
                if len(self._records) + additions > self.max_records:
                    raise MemoryError("storage_capacity_exceeded")
                updated = dict(self._records)
                updated.update(prepared)
                self._records = updated
                return

            self._db.execute("BEGIN IMMEDIATE")
            try:
                existing = set()
                for record_id in prepared:
                    row = self._db.execute(
                        "SELECT 1 FROM encrypted_records WHERE namespace=? AND record_id=?",
                        (self.namespace, record_id),
                    ).fetchone()
                    if row is not None:
                        existing.add(record_id)
                count = self._db.execute(
                    "SELECT COUNT(*) FROM encrypted_records WHERE namespace=?",
                    (self.namespace,),
                ).fetchone()[0]
                if count + sum(record_id not in existing for record_id in prepared) > self.max_records:
                    raise MemoryError("storage_capacity_exceeded")
                for record_id, stored in prepared.items():
                    envelope = stored.envelope
                    self._db.execute(
                        """
                        INSERT INTO encrypted_records
                        (namespace, record_id, key_id, nonce, ciphertext, aad, version, algorithm, key_version)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ON CONFLICT(namespace, record_id) DO UPDATE SET
                            key_id=excluded.key_id,
                            nonce=excluded.nonce,
                            ciphertext=excluded.ciphertext,
                            aad=excluded.aad,
                            version=excluded.version,
                            algorithm=excluded.algorithm,
                        key_version=excluded.key_version
                        """,
                        (self.namespace, record_id, envelope.key_id, envelope.nonce,
                         envelope.ciphertext, envelope.aad, envelope.version, envelope.algorithm,\n                     envelope.key_version),
                    )
                self._db.execute("COMMIT")
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    def put_many_if_absent(
        self,
        records: tuple[tuple[str, bytes, str], ...] | list[tuple[str, bytes, str]],
    ) -> int:
        """Atomically insert absent records; identical existing values are idempotent.

        Existing ciphertext is authenticated and decrypted while the SQLite
        write transaction is held, so concurrent connections cannot replace a
        record between the existence check and publication.
        """
        self._ensure_open()
        if type(records) not in (tuple, list) or not records:
            raise ValueError("encrypted_record_batch_required")
        prepared: dict[str, tuple[bytes, StoredCiphertext]] = {}
        for entry in records:
            if type(entry) is not tuple or len(entry) != 3:
                raise ValueError("invalid_encrypted_record_batch_entry")
            record_id, plaintext, key_id = entry
            if not self._valid_id(record_id, self.MAX_RECORD_ID_BYTES):
                raise ValueError("record_id_required")
            if type(plaintext) is not bytes:
                raise TypeError("plaintext_must_be_bytes")
            if not self._valid_id(key_id, self.MAX_KEY_ID_BYTES):
                raise ValueError("key_id_required")
            if record_id in prepared:
                raise ValueError("duplicate_encrypted_record_batch_id")
            envelope = self.cipher.encrypt(
                plaintext, key_id=key_id, aad=self._aad(record_id),
            )
            prepared[record_id] = (
                plaintext, StoredCiphertext(record_id, envelope),
            )

        with self._lock:
            self._ensure_open()
            if self._db is None:
                missing: dict[str, StoredCiphertext] = {}
                for record_id, (plaintext, stored) in prepared.items():
                    existing = self._records.get(record_id)
                    if existing is None:
                        missing[record_id] = stored
                        continue
                    envelope = existing.envelope
                    if envelope.aad != self._aad(record_id):
                        raise ValueError("storage_metadata_integrity_failed")
                    if self.cipher.decrypt(envelope) != plaintext:
                        raise ValueError("encrypted_record_conflict")
                if len(self._records) + len(missing) > self.max_records:
                    raise MemoryError("storage_capacity_exceeded")
                updated = dict(self._records)
                updated.update(missing)
                self._records = updated
                return len(missing)

            self._db.execute("BEGIN IMMEDIATE")
            try:
                missing: dict[str, StoredCiphertext] = {}
                for record_id, (plaintext, stored) in prepared.items():
                    row = self._db.execute(
                        "SELECT key_id, nonce, ciphertext, aad, version, algorithm, key_version "
                        "FROM encrypted_records WHERE namespace=? AND record_id=?",
                        (self.namespace, record_id),
                    ).fetchone()
                    if row is None:
                        missing[record_id] = stored
                        continue
                    envelope = self._envelope(row)
                    if envelope.aad != self._aad(record_id):
                        raise ValueError("storage_metadata_integrity_failed")
                    if self.cipher.decrypt(envelope) != plaintext:
                        raise ValueError("encrypted_record_conflict")

                count = self._db.execute(
                    "SELECT COUNT(*) FROM encrypted_records WHERE namespace=?",
                    (self.namespace,),
                ).fetchone()[0]
                if count + len(missing) > self.max_records:
                    raise MemoryError("storage_capacity_exceeded")
                for record_id, stored in missing.items():
                    envelope = stored.envelope
                    self._db.execute(
                        """
                        INSERT INTO encrypted_records
                        (namespace, record_id, key_id, nonce, ciphertext, aad, version, algorithm, key_version)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (self.namespace, record_id, envelope.key_id, envelope.nonce,
                         envelope.ciphertext, envelope.aad, envelope.version, envelope.algorithm,\n                     envelope.key_version),
                    )
                self._db.execute("COMMIT")
                return len(missing)
            except BaseException:
                if self._db.in_transaction:
                    self._db.execute("ROLLBACK")
                raise

    def get(self, record_id: str) -> bytes | None:
        self._ensure_open()
        if not self._valid_id(record_id, self.MAX_RECORD_ID_BYTES):
            return None
        with self._lock:
            self._ensure_open()
            if self._db is None:
                stored = self._records.get(record_id)
                if stored is None:
                    return None
                envelope = stored.envelope
            else:
                row = self._db.execute(
                    """
                    SELECT key_id, nonce, ciphertext, aad, version, algorithm, key_version
                    FROM encrypted_records WHERE namespace=? AND record_id=?
                    """,
                    (self.namespace, record_id),
                ).fetchone()
                if row is None:
                    return None
                envelope = self._envelope(row)
            if envelope.aad != self._aad(record_id):
                raise ValueError("storage_metadata_integrity_failed")
            return self.cipher.decrypt(envelope)

    def delete(self, record_id: str) -> bool:
        self._ensure_open()
        if not self._valid_id(record_id, self.MAX_RECORD_ID_BYTES):
            return False
        with self._lock:
            self._ensure_open()
            if self._db is None:
                return self._records.pop(record_id, None) is not None
            cursor = self._db.execute(
                "DELETE FROM encrypted_records WHERE namespace=? AND record_id=?",
                (self.namespace, record_id),
            )
            return cursor.rowcount > 0

    def __len__(self) -> int:
        self._ensure_open()
        with self._lock:
            self._ensure_open()
            if self._db is None:
                return len(self._records)
            return self._db.execute(
                "SELECT COUNT(*) FROM encrypted_records WHERE namespace=?",
                (self.namespace,),
            ).fetchone()[0]

    def snapshot_ciphertext(self) -> tuple[StoredCiphertext, ...]:
        """Return ciphertext records for a persistence backend; no plaintext is exposed."""
        with self._lock:
            self._ensure_open()
            if self._db is None:
                return tuple(self._records.values())
            rows = self._db.execute(
                """
                SELECT record_id, key_id, nonce, ciphertext, aad, version, algorithm, key_version
                FROM encrypted_records WHERE namespace=? ORDER BY record_id
                """,
                (self.namespace,),
            ).fetchall()
            return tuple(
                StoredCiphertext(row[0], self._envelope(row[1:]))
                for row in rows
            )

    def close(self) -> None:
        with self._lock:
            if not self._closed:
                if self._db is not None:
                    self._db.close()
                    self._db = None
                self._closed = True

    def __enter__(self) -> "EncryptedRecordStore":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()
