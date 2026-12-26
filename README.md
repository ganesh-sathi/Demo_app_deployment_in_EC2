# Document S3 Loader

A small Python package for uploading a local document to an AWS S3 bucket.
The uploader reads its AWS settings from `tests/.env`. Keep real credentials
out of source code and version control.

## AWS configuration

Create `tests/.env` with the bucket and region. For local credentials you can
also include the access key pair; on EC2, the recommended option is to attach
an IAM role to the instance and omit those two keys.

```dotenv
BUCKET_NAME=your-bucket-name
REGION_NAME=ap-south-1

# Optional for local use; omit on EC2 when using an instance role.
ACCESS_KEY=your-access-key-id
SECRET_KEY=your-secret-access-key
```

The `.env` file is ignored by Git. Never commit it or share its contents.

## Setup

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
```

## Usage

```python
from document_s3_loader import upload_document

upload_document(
    file_path="documents/report.pdf",
    bucket_name="my-document-bucket",
    object_key="incoming/report.pdf",
)
```

For local development, configure a named AWS CLI profile without putting
credentials in the project:

```powershell
aws configure --profile documents
$env:AWS_PROFILE = "documents"
$env:S3_BUCKET_NAME = "your-bucket-name"
$env:S3_OBJECT_KEY = "incoming/report.pdf"
document-s3-upload documents/report.pdf
```

The profile must be authorized for `s3:PutObject` to the target bucket/key.
Use `AWS_REGION` or `AWS_DEFAULT_REGION` to override the default region
(`ap-south-1`). In AWS-hosted environments, prefer an IAM role over static
access keys. Verify local identity with `aws sts get-caller-identity
--profile documents`.

The function raises `FileNotFoundError` if the local path is not a file,
`ValueError` if the bucket name or object key is empty, and an actionable
`RuntimeError` if boto3 cannot find credentials. Other AWS upload errors are
propagated from boto3.

## Tests

```powershell
python -m pytest
```

Tests use a mocked S3 client and do not require AWS credentials or network access.

## Docker deployment on EC2

Install Docker Engine and the Docker Compose plugin on the EC2 instance, then
copy or clone the project to the instance. Attach an IAM role that has
`s3:PutObject` permission scoped to the destination bucket. Create
`tests/.env` on the instance with `BUCKET_NAME` and `REGION_NAME`; omit
`ACCESS_KEY` and `SECRET_KEY` to use the instance role. If using static keys,
protect the file with `chmod 600 tests/.env`.

Run the one-shot uploader from the project directory:

```sh
APP_UID=$(id -u) APP_GID=$(id -g) docker compose run --build --rm purchase-order-uploader
```

Compose mounts `data_source/` so the incremented purchase order remains on the
instance, and the container image excludes `.env` and test files. Each run
increments and uploads three successive purchase-order numbers.
