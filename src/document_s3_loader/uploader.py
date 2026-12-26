import boto3
from botocore.exceptions import ClientError, NoCredentialsError
import json
import os
from pathlib import Path
from typing import Protocol
from dotenv import load_dotenv


LOCAL_FILE_PATH = "data_source/project_requriements.pdf"
S3_OBJECT_KEY = "documents/document.json"  # Destination path & filename inside S3

ENV_FILE = Path(__file__).resolve().parents[2] / "tests" / ".env"


class S3Client(Protocol):
    def upload_file(self, filename: str, bucket: str, object_key: str) -> None: ...


def _create_s3_client() -> S3Client:
    session = boto3.Session(
        profile_name=os.environ.get("AWS_PROFILE"),
        region_name=(
            os.environ.get("AWS_REGION")
            or os.environ.get("AWS_DEFAULT_REGION")
            or "ap-south-1"
        ),
    )
    return session.client("s3")


def upload_document(
    file_path: str | Path,
    bucket_name: str,
    object_key: str,
    s3_client: S3Client | None = None,
) -> None:
    document = Path(file_path)
    if not document.is_file():
        raise FileNotFoundError(f"Document does not exist or is not a file: {document}")
    if not bucket_name or not bucket_name.strip():
        raise ValueError("Bucket name must not be empty")
    if not object_key or not object_key.strip():
        raise ValueError("Object key must not be empty")

    client = s3_client if s3_client is not None else _create_s3_client()
    try:
        client.upload_file(str(document), bucket_name, object_key)
    except NoCredentialsError as exc:
        raise RuntimeError(
            "AWS credentials were not found. Configure an AWS profile or IAM role."
        ) from exc


def _load_aws_settings() -> dict[str, str]:
    load_dotenv(ENV_FILE)
    required_names = ("BUCKET_NAME", "REGION_NAME")
    settings = {
        "BUCKET_NAME": os.environ.get("BUCKET_NAME", ""),
        "ACCESS_KEY": os.environ.get("ACCESS_KEY", ""),
        "SECRET_KEY": os.environ.get("SECRET_KEY", ""),
        "REGION_NAME": os.environ.get("REGION_NAME", ""),
    }
    missing = [name for name in required_names if not settings[name]]
    if missing:
        raise RuntimeError(
            f"Missing required settings in {ENV_FILE}: {', '.join(missing)}"
        )
    if bool(settings["ACCESS_KEY"]) != bool(settings["SECRET_KEY"]):
        raise RuntimeError("ACCESS_KEY and SECRET_KEY must either both be set or both be omitted")
    return settings

def upload_to_s3(file_path: str, bucket: str, object_key: str) -> bool:
    settings = _load_aws_settings()
    client_options = {"region_name": settings["REGION_NAME"]}
    if settings["ACCESS_KEY"]:
        client_options["aws_access_key_id"] = settings["ACCESS_KEY"]
        client_options["aws_secret_access_key"] = settings["SECRET_KEY"]
    s3_client = boto3.client("s3", **client_options)

    try:
        s3_client.upload_file(file_path, bucket, object_key)
        print(f"Successfully uploaded {file_path} to s3://{bucket}/{object_key}")
        return True
    except ClientError as e:
        print(f"Upload failed: {e}")
        return False


def upload_purchase_order_to_s3(file_path: str, bucket: str, object_key: str) -> bool:
    for iteration in range(5):
        with open(file_path, "r", encoding="utf-8") as file:
            purchase_order = json.load(file)

        try:
            order = purchase_order["purchase_order"]
            current_po_number = order["po_number"]
        except (KeyError, TypeError) as exc:
            raise ValueError(
                "JSON must contain purchase_order.po_number"
            ) from exc

        if not isinstance(current_po_number, str):
            raise ValueError("po_number must be a string ending with a numeric sequence")
        prefix, separator, current_number = current_po_number.rpartition("-")
        if not separator or not current_number.isdigit():
            raise ValueError("po_number must end with a numeric sequence")

        updated_po_number = (
            f"{prefix}-{int(current_number) + 1:0{len(current_number)}d}"
        )
        order["po_number"] = updated_po_number
        with open(file_path, "w", encoding="utf-8") as file:
            json.dump(purchase_order, file, indent=2)
            file.write("\n")

        object_key = updated_po_number
        for attempt in range(3):
            if upload_to_s3(file_path, bucket, object_key):
                break
            if attempt < 2:
                print("Retrying upload...")
        else:
            return False

    return True

if __name__ == "__main__":
    #upload_to_s3(LOCAL_FILE_PATH, BUCKET_NAME, S3_OBJECT_KEY)
    local_file_path = "data_source/purchase_order.json"
    bucket_name = _load_aws_settings()["BUCKET_NAME"]
    upload_purchase_order_to_s3(local_file_path, bucket_name, S3_OBJECT_KEY)