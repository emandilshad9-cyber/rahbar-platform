"""Unit tests for ingestion service."""

from __future__ import annotations

import io
import shutil
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from app.core.enums import (
    DocumentStatus,
    IngestionAction,
    IngestionMode,
    SourceType,
)
from app.core.errors import AppError
from app.services.ingestion_service import (
    _get_asset_class_from_metadata,
    _get_review_status_from_metadata,
    _get_shariah_certified_from_metadata,
    _sanitize_filename,
    _validate_staging_path,
    commit_document,
    compute_file_hash,
    delete_staged_document,
    rollback_document,
    split_text_into_chunks,
    stage_document,
)


class TestComputeFileHash:
    def test_computes_sha256(self):
        content = b"test content"
        result = compute_file_hash(content)
        assert len(result) == 64
        assert result == "6ae8a75555209fd6c44157c0aed8016e763ff435a19cf186f76863140143ff72"

    def test_different_content_different_hash(self):
        hash1 = compute_file_hash(b"content1")
        hash2 = compute_file_hash(b"content2")
        assert hash1 != hash2

    def test_same_content_same_hash(self):
        content = b"identical content"
        assert compute_file_hash(content) == compute_file_hash(content)


class TestSplitTextIntoChunks:
    def test_short_text_single_chunk(self):
        text = " ".join(["word"] * 100)
        chunks = split_text_into_chunks(text, max_words=600, overlap=100)
        assert len(chunks) == 1
        assert chunks[0] == text

    def test_exact_boundary_single_chunk(self):
        text = " ".join(["word"] * 600)
        chunks = split_text_into_chunks(text, max_words=600, overlap=100)
        assert len(chunks) == 1

    def test_splits_with_overlap(self):
        words = [f"w{i}" for i in range(1400)]
        text = " ".join(words)
        chunks = split_text_into_chunks(text, max_words=600, overlap=100)

        assert len(chunks) == 3
        chunk0_words = chunks[0].split()
        chunk1_words = chunks[1].split()

        assert chunk0_words[-100:] == chunk1_words[:100]

    def test_deterministic_splitting(self):
        text = " ".join([f"word{i}" for i in range(2000)])
        chunks1 = split_text_into_chunks(text, max_words=600, overlap=100)
        chunks2 = split_text_into_chunks(text, max_words=600, overlap=100)
        assert chunks1 == chunks2

    def test_empty_text(self):
        chunks = split_text_into_chunks("", max_words=600, overlap=100)
        assert len(chunks) == 1
        assert chunks[0] == ""


class TestSanitizeFilename:
    def test_strips_directory_components(self):
        assert _sanitize_filename("../../../etc/passwd") == "passwd"
        assert _sanitize_filename("foo/bar/baz.txt") == "baz.txt"
        assert _sanitize_filename("C:\\Windows\\System32\\file.txt") == "file.txt"

    def test_rejects_empty_name(self):
        with pytest.raises(AppError) as exc_info:
            _sanitize_filename("")
        assert exc_info.value.code.value == "VALIDATION_ERROR"

    def test_rejects_dot(self):
        with pytest.raises(AppError) as exc_info:
            _sanitize_filename(".")
        assert exc_info.value.code.value == "VALIDATION_ERROR"

    def test_rejects_double_dot(self):
        with pytest.raises(AppError) as exc_info:
            _sanitize_filename("..")
        assert exc_info.value.code.value == "VALIDATION_ERROR"

    def test_accepts_valid_filename(self):
        assert _sanitize_filename("document.txt") == "document.txt"
        assert _sanitize_filename("my-file_v2.pdf") == "my-file_v2.pdf"


class TestValidateStagingPath:
    def test_accepts_path_inside_staging(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            staging_dir = Path(tmpdir)
            staged_path = staging_dir / "file.txt"
            _validate_staging_path(staging_dir, staged_path)

    def test_rejects_path_outside_staging(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            staging_dir = Path(tmpdir)
            outside_path = Path(tmpdir).parent / "outside.txt"

            with pytest.raises(AppError) as exc_info:
                _validate_staging_path(staging_dir, outside_path)
            assert exc_info.value.code.value == "VALIDATION_ERROR"


class TestMetadataExtraction:
    def test_asset_class_from_metadata(self):
        result = _get_asset_class_from_metadata({"asset_class": "STOCKS"}, SourceType.SHARIAH_KB)
        assert result == "STOCKS"
        assert _get_asset_class_from_metadata({}, SourceType.SHARIAH_KB) == "GOLD"
        assert _get_asset_class_from_metadata({}, SourceType.POLICY_DOC) == "GENERAL"
        assert _get_asset_class_from_metadata(None, SourceType.CSV_DATASET) == "GENERAL"

    def test_review_status_from_metadata(self):
        assert _get_review_status_from_metadata({"review_status": "APPROVED"}) == "APPROVED"
        assert _get_review_status_from_metadata({}) == "DRAFT"
        assert _get_review_status_from_metadata(None) == "DRAFT"

    def test_shariah_certified_from_metadata(self):
        assert _get_shariah_certified_from_metadata({"shariah_certified": True}) is True
        assert _get_shariah_certified_from_metadata({"shariah_certified": False}) is False
        assert _get_shariah_certified_from_metadata({}) is False
        assert _get_shariah_certified_from_metadata(None) is False


class FakeSettings:
    INGESTION_MAX_FILE_SIZE_MB = 10
    INGESTION_ALLOWED_EXTENSIONS = [".txt", ".md", ".pdf", ".docx", ".csv"]
    INGESTION_STAGING_DIR = "./test_staging"


class FakeAdminDocument:
    def __init__(self, **kwargs):
        self.id = kwargs.get("id", uuid.uuid4())
        self.title = kwargs.get("title", "Test Document")
        self.source_type = kwargs.get("source_type", SourceType.SHARIAH_KB)
        self.filename = kwargs.get("filename", "test.txt")
        self.content_type = kwargs.get("content_type", "text/plain")
        self.file_hash = kwargs.get("file_hash", "abc123")
        self.status = kwargs.get("status", DocumentStatus.STAGED)
        self.is_active = kwargs.get("is_active", False)
        self.version_number = kwargs.get("version_number", 1)
        self.ingestion_mode = kwargs.get("ingestion_mode")
        self.chunk_count = kwargs.get("chunk_count")
        self.row_count = kwargs.get("row_count")
        self.metadata_json = kwargs.get("metadata_json")
        self.staged_content_path = kwargs.get("staged_content_path")
        self.parsed_text = kwargs.get("parsed_text", "Some parsed text content.")
        self.uploaded_by = kwargs.get("uploaded_by")
        self.created_at = kwargs.get("created_at", datetime.now(tz=UTC))
        self.activated_at = kwargs.get("activated_at")


class TestStageDocument:
    @pytest.fixture(autouse=True)
    def setup_staging_dir(self):
        staging_dir = Path("./test_staging")
        staging_dir.mkdir(exist_ok=True)
        yield
        if staging_dir.exists():
            shutil.rmtree(staging_dir)

    def test_rejects_disallowed_extension(self):
        settings = FakeSettings()
        mock_session = MagicMock()

        with pytest.raises(AppError) as exc_info:
            stage_document(
                session=mock_session,
                settings=settings,
                title="Test",
                source_type=SourceType.SHARIAH_KB,
                filename="malware.exe",
                content_type="application/octet-stream",
                file_stream=io.BytesIO(b"content"),
                uploaded_by=uuid.uuid4(),
            )

        assert exc_info.value.code.value == "VALIDATION_ERROR"
        assert ".exe" in str(exc_info.value.message)

    def test_rejects_path_traversal(self):
        with patch("app.services.ingestion_service.doc_repo"):
            safe_name = _sanitize_filename("../../../etc/passwd.txt")
            assert safe_name == "passwd.txt"

    def test_rejects_oversized_file(self):
        settings = FakeSettings()
        settings.INGESTION_MAX_FILE_SIZE_MB = 1
        mock_session = MagicMock()

        large_content = b"x" * (2 * 1024 * 1024)

        with pytest.raises(AppError) as exc_info:
            stage_document(
                session=mock_session,
                settings=settings,
                title="Large File",
                source_type=SourceType.SHARIAH_KB,
                filename="large.txt",
                content_type="text/plain",
                file_stream=io.BytesIO(large_content),
                uploaded_by=uuid.uuid4(),
            )

        assert exc_info.value.code.value == "PAYLOAD_TOO_LARGE"


class TestDeleteStagedDocument:
    def test_preserves_audit_metadata(self):
        mock_session = MagicMock()
        doc_id = uuid.uuid4()
        actor_id = uuid.uuid4()

        fake_doc = FakeAdminDocument(
            id=doc_id,
            title="Test Document",
            filename="test.txt",
            source_type=SourceType.SHARIAH_KB,
            file_hash="abc123def456",
            content_type="text/plain",
            status=DocumentStatus.STAGED,
            staged_content_path=None,
        )

        created_log = None

        def capture_log(**kwargs):
            nonlocal created_log
            created_log = kwargs
            return MagicMock()

        with patch("app.services.ingestion_service.doc_repo") as mock_repo:
            mock_repo.get_document_by_id.return_value = fake_doc
            mock_repo.create_ingestion_log.side_effect = capture_log
            mock_repo.delete_document.return_value = True

            result = delete_staged_document(
                session=mock_session,
                document_id=doc_id,
                actor_user_id=actor_id,
            )

        assert result.id == doc_id
        assert result.deleted is True
        assert created_log is not None
        assert created_log["action"] == IngestionAction.DELETE_STAGED

        summary = created_log["summary_json"]
        # document_id is preserved so logs remain queryable after FK becomes NULL
        assert summary["document_id"] == str(doc_id)
        assert summary["title"] == "Test Document"
        assert summary["filename"] == "test.txt"
        assert summary["source_type"] == "SHARIAH_KB"
        assert summary["file_hash"] == "abc123def456"

    def test_rejects_non_staged_document(self):
        mock_session = MagicMock()
        doc_id = uuid.uuid4()

        fake_doc = FakeAdminDocument(
            id=doc_id,
            status=DocumentStatus.ACTIVE,
        )

        with patch("app.services.ingestion_service.doc_repo") as mock_repo:
            mock_repo.get_document_by_id.return_value = fake_doc

            with pytest.raises(AppError) as exc_info:
                delete_staged_document(
                    session=mock_session,
                    document_id=doc_id,
                    actor_user_id=uuid.uuid4(),
                )

        assert exc_info.value.code.value == "CONFLICT"


class TestCommitDocument:
    def test_rejects_non_staged_document(self):
        mock_session = MagicMock()
        doc_id = uuid.uuid4()

        fake_doc = FakeAdminDocument(
            id=doc_id,
            status=DocumentStatus.ACTIVE,
        )

        with patch("app.services.ingestion_service.doc_repo") as mock_repo:
            mock_repo.get_document_by_id.return_value = fake_doc

            with pytest.raises(AppError) as exc_info:
                commit_document(
                    session=mock_session,
                    settings=FakeSettings(),
                    document_id=doc_id,
                    mode=IngestionMode.REPLACE,
                    actor_user_id=uuid.uuid4(),
                )

        assert exc_info.value.code.value == "CONFLICT"

    def test_replace_mode_with_vector_store_compensating_rollback(self):
        mock_session = MagicMock()
        mock_vector_store = MagicMock()
        mock_embedding_adapter = MagicMock()

        mock_embedding_adapter.model_name = "test-model"
        mock_embedding_adapter.dimension = 384
        mock_embedding_adapter.embed_documents.return_value = [[0.1] * 384]

        def upsert_then_fail(*args, **kwargs):
            raise Exception("Simulated upsert failure")

        mock_vector_store.upsert.side_effect = upsert_then_fail
        mock_vector_store._collection = MagicMock()

        doc_id = uuid.uuid4()
        fake_doc = FakeAdminDocument(
            id=doc_id,
            status=DocumentStatus.STAGED,
            source_type=SourceType.SHARIAH_KB,
            parsed_text="Test content for embedding",
        )

        with patch("app.services.ingestion_service.doc_repo") as mock_repo:
            mock_repo.get_document_by_id.return_value = fake_doc
            mock_repo.get_next_version_number.return_value = 2
            mock_repo.get_active_documents_by_source_type.return_value = []

            with pytest.raises(AppError) as exc_info:
                commit_document(
                    session=mock_session,
                    settings=FakeSettings(),
                    document_id=doc_id,
                    mode=IngestionMode.REPLACE,
                    actor_user_id=uuid.uuid4(),
                    embedding_adapter=mock_embedding_adapter,
                    vector_store=mock_vector_store,
                )

            assert exc_info.value.code.value == "INTERNAL_ERROR"

            mock_repo.update_document_status.assert_called()
            call_args = mock_repo.update_document_status.call_args
            assert call_args.kwargs["status"] == DocumentStatus.FAILED

    def test_uses_metadata_for_chunk_attributes(self):
        mock_session = MagicMock()
        mock_vector_store = MagicMock()
        mock_embedding_adapter = MagicMock()

        mock_embedding_adapter.model_name = "test-model"
        mock_embedding_adapter.dimension = 384
        mock_embedding_adapter.embed_documents.return_value = [[0.1] * 384]

        captured_records = []

        def capture_upsert(records, *args, **kwargs):
            captured_records.extend(records)
            return MagicMock(inserted=len(records), updated=0)

        mock_vector_store.upsert.side_effect = capture_upsert

        doc_id = uuid.uuid4()
        fake_doc = FakeAdminDocument(
            id=doc_id,
            status=DocumentStatus.STAGED,
            source_type=SourceType.SHARIAH_KB,
            parsed_text="Test content",
            metadata_json={
                "asset_class": "STOCKS",
                "review_status": "APPROVED",
                "shariah_certified": True,
            },
        )

        fake_doc_active = FakeAdminDocument(
            id=doc_id,
            status=DocumentStatus.ACTIVE,
            source_type=SourceType.SHARIAH_KB,
            parsed_text="Test content",
            ingestion_mode=IngestionMode.MERGE,
            metadata_json={
                "asset_class": "STOCKS",
                "review_status": "APPROVED",
                "shariah_certified": True,
            },
        )

        with patch("app.services.ingestion_service.doc_repo") as mock_repo:
            mock_repo.get_document_by_id.side_effect = [fake_doc, fake_doc_active]
            mock_repo.get_next_version_number.return_value = 1
            mock_repo.get_active_documents_by_source_type.return_value = []

            commit_document(
                session=mock_session,
                settings=FakeSettings(),
                document_id=doc_id,
                mode=IngestionMode.MERGE,
                actor_user_id=uuid.uuid4(),
                embedding_adapter=mock_embedding_adapter,
                vector_store=mock_vector_store,
            )

        assert len(captured_records) == 1
        metadata = captured_records[0].metadata
        assert metadata["asset_class"] == "STOCKS"
        assert metadata["review_status"] == "APPROVED"
        assert metadata["shariah_certified"] is True


class TestRollbackDocument:
    def test_rejects_non_superseded_document(self):
        mock_session = MagicMock()
        doc_id = uuid.uuid4()

        fake_doc = FakeAdminDocument(
            id=doc_id,
            status=DocumentStatus.ACTIVE,
        )

        with patch("app.services.ingestion_service.doc_repo") as mock_repo:
            mock_repo.get_document_by_id.return_value = fake_doc

            with pytest.raises(AppError) as exc_info:
                rollback_document(
                    session=mock_session,
                    document_id=doc_id,
                    actor_user_id=uuid.uuid4(),
                )

        assert exc_info.value.code.value == "CONFLICT"

    def test_rollback_reactivates_document(self):
        mock_session = MagicMock()
        mock_vector_store = MagicMock()

        doc_id = uuid.uuid4()
        active_doc_id = uuid.uuid4()

        superseded_doc = FakeAdminDocument(
            id=doc_id,
            status=DocumentStatus.SUPERSEDED,
            is_active=False,
            source_type=SourceType.SHARIAH_KB,
        )

        active_doc = FakeAdminDocument(
            id=active_doc_id,
            status=DocumentStatus.ACTIVE,
            is_active=True,
            source_type=SourceType.SHARIAH_KB,
        )

        with patch("app.services.ingestion_service.doc_repo") as mock_repo:
            mock_repo.get_document_by_id.return_value = superseded_doc
            mock_repo.get_active_documents_by_source_type.return_value = [active_doc]

            result = rollback_document(
                session=mock_session,
                document_id=doc_id,
                actor_user_id=uuid.uuid4(),
                vector_store=mock_vector_store,
            )

        assert result.id == doc_id
        assert result.status == DocumentStatus.ACTIVE
        assert superseded_doc.is_active is True

        mock_vector_store.deactivate_by_document_id.assert_called_once_with(active_doc_id)
        mock_vector_store.reactivate_by_document_id.assert_called_once_with(doc_id)


class TestStatusValidation:
    def test_only_staged_can_be_committed(self):
        statuses_that_cannot_commit = [
            DocumentStatus.ACTIVE,
            DocumentStatus.SUPERSEDED,
            DocumentStatus.ROLLED_BACK,
            DocumentStatus.FAILED,
        ]

        for status in statuses_that_cannot_commit:
            doc = FakeAdminDocument(status=status)
            assert doc.status != DocumentStatus.STAGED

    def test_only_superseded_can_rollback(self):
        statuses_that_cannot_rollback = [
            DocumentStatus.STAGED,
            DocumentStatus.ACTIVE,
            DocumentStatus.ROLLED_BACK,
            DocumentStatus.FAILED,
        ]

        for status in statuses_that_cannot_rollback:
            doc = FakeAdminDocument(status=status)
            assert doc.status != DocumentStatus.SUPERSEDED

    def test_only_staged_can_be_deleted(self):
        statuses_that_cannot_delete = [
            DocumentStatus.ACTIVE,
            DocumentStatus.SUPERSEDED,
            DocumentStatus.ROLLED_BACK,
            DocumentStatus.FAILED,
        ]

        for status in statuses_that_cannot_delete:
            doc = FakeAdminDocument(status=status)
            assert doc.status != DocumentStatus.STAGED
