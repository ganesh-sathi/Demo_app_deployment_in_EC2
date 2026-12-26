from pathlib import Path
from unittest.mock import Mock

import pytest
from botocore.exceptions import NoCredentialsError

from document_s3_loader import upload_document
from document_s3_loader.uploader import _create_s3_client


def test_upload_document_calls_s3_client(tmp_path: Path) -> None:
    document = tmp_path / "report.pdf"
    document.write_bytes(b"document contents")
    s3_client = Mock()

    upload_document(document, "my-bucket", "incoming/report.pdf", s3_client)

    s3_client.upload_file.assert_called_once_with(
        str(document), "my-bucket", "incoming/report.pdf"
    )


def test_upload_document_rejects_missing_file(tmp_path: Path) -> None:
    s3_client = Mock()

    with pytest.raises(FileNotFoundError):
        upload_document(tmp_path / "missing.pdf", "my-bucket", "missing.pdf", s3_client)

    s3_client.upload_file.assert_not_called()


@pytest.mark.parametrize(
    ("bucket_name", "object_key"),
    [("", "report.pdf"), ("my-bucket", "")],
)
def test_upload_document_rejects_empty_s3_location(
    tmp_path: Path, bucket_name: str, object_key: str
) -> None:
    document = tmp_path / "report.pdf"
    document.write_bytes(b"document contents")
    s3_client = Mock()

    with pytest.raises(ValueError):
        upload_document(document, bucket_name, object_key, s3_client)

    s3_client.upload_file.assert_not_called()


def test_upload_document_explains_missing_aws_credentials(
    tmp_path: Path,
) -> None:
    document = tmp_path / "report.pdf"
    document.write_bytes(b"document contents")
    s3_client = Mock()
    s3_client.upload_file.side_effect = NoCredentialsError()

    with pytest.raises(RuntimeError, match="AWS credentials were not found"):
        upload_document(document, "my-bucket", "report.pdf", s3_client)


def test_s3_client_uses_configured_profile_and_region(monkeypatch: pytest.MonkeyPatch) -> None:
    session = Mock()
    boto3_session = Mock(return_value=session)
    monkeypatch.setattr("document_s3_loader.uploader.boto3.Session", boto3_session)
    monkeypatch.setenv("AWS_PROFILE", "documents")
    monkeypatch.setenv("AWS_REGION", "us-west-2")

    _create_s3_client()

    boto3_session.assert_called_once_with(
        profile_name="documents", region_name="us-west-2"
    )
    session.client.assert_called_once_with("s3")
