import math
import os
import re
from contextlib import asynccontextmanager
from typing import Any, Literal

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .infrai_client import InfraiClient, InfraiError

MediaPurpose = Literal["donor_receipt", "volunteer_reminder", "campaign_report"]
MIB = 1024 * 1024
PART_SIZES = {
    "donor_receipt": 5 * MIB,
    "volunteer_reminder": 8 * MIB,
    "campaign_report": 16 * MIB,
}


class UploadRequest(BaseModel):
    purpose: MediaPurpose
    campaign_id: str = Field(min_length=1, max_length=80)
    filename: str = Field(min_length=1, max_length=180)
    size_bytes: int = Field(gt=0)


class SignedPart(BaseModel):
    part_number: int
    method: Literal["PUT"] = "PUT"
    url: str


class UploadSession(BaseModel):
    upload_id: str
    object_key: str
    part_size_bytes: int
    parts: list[SignedPart]


class UploadedPart(BaseModel):
    part_number: int = Field(ge=1)
    etag: str = Field(min_length=1)


class CompleteRequest(BaseModel):
    parts: list[UploadedPart] = Field(min_length=1)


def object_key(request: UploadRequest) -> str:
    clean_name = re.sub(r"[^A-Za-z0-9._-]+", "-", request.filename).strip("-.")
    if not clean_name:
        clean_name = "media.bin"
    return f"campaigns/{request.campaign_id}/{request.purpose}/{clean_name}"


def plan_parts(purpose: MediaPurpose, size_bytes: int) -> tuple[int, int]:
    part_size = PART_SIZES[purpose]
    return part_size, math.ceil(size_bytes / part_size)


class MediaUploadCoordinator:
    def __init__(self, client: Any, bucket: str) -> None:
        self.client = client
        self.bucket = bucket

    def prepare_bucket(self) -> bool:
        try:
            self.client.get_bucket(self.bucket)
        except InfraiError as error:
            if error.status_code != 404:
                raise
            self.client.create_bucket(self.bucket)
            return True
        return False

    def start(self, request: UploadRequest) -> UploadSession:
        key = object_key(request)
        part_size, count = plan_parts(request.purpose, request.size_bytes)
        created = self.client.create_multipart(self.bucket, key)
        upload_id = created["upload_id"]
        parts = [
            SignedPart(part_number=n, url=self.client.presign_part(upload_id, n)["url"])
            for n in range(1, count + 1)
        ]
        return UploadSession(
            upload_id=upload_id,
            object_key=key,
            part_size_bytes=part_size,
            parts=parts,
        )

    def finish(self, upload_id: str, request: CompleteRequest) -> dict:
        ordered = sorted(request.parts, key=lambda part: part.part_number)
        return self.client.complete_multipart(upload_id, [part.model_dump() for part in ordered])


client = InfraiClient()
coordinator = MediaUploadCoordinator(client, os.getenv("MEDIA_BUCKET", "nonprofit-media"))


@asynccontextmanager
async def lifespan(_: FastAPI):
    coordinator.prepare_bucket()
    yield


app = FastAPI(title="Nonprofit media multipart uploads", lifespan=lifespan)


def client_error(error: InfraiError) -> HTTPException:
    status = error.status_code if 400 <= error.status_code < 500 else 502
    return HTTPException(status_code=status, detail={"code": error.code, "message": str(error)})


@app.post("/media/uploads", response_model=UploadSession)
def start_upload(request: UploadRequest) -> UploadSession:
    try:
        return coordinator.start(request)
    except InfraiError as error:
        raise client_error(error) from error


@app.post("/media/uploads/{upload_id}/complete")
def complete_upload(upload_id: str, request: CompleteRequest) -> dict:
    try:
        return coordinator.finish(upload_id, request)
    except InfraiError as error:
        raise client_error(error) from error
