from nonprofit_media.media_upload_service import MediaUploadCoordinator, UploadRequest


class RecordingStorage:
    def __init__(self) -> None:
        self.signed_parts: list[int] = []

    def create_bucket(self, name: str) -> dict:
        return {"name": name}

    def get_bucket(self, name: str) -> dict:
        return {"name": name}

    def create_multipart(self, bucket: str, key: str) -> dict:
        return {"upload_id": "upload-123"}

    def presign_part(self, upload_id: str, part_number: int) -> dict:
        self.signed_parts.append(part_number)
        return {"url": f"https://uploads.example/part/{part_number}"}

    def complete_multipart(self, upload_id: str, parts: list[dict]) -> dict:
        return {"upload_id": upload_id, "parts": parts}


def test_campaign_report_gets_larger_parts_and_every_part_is_signed() -> None:
    storage = RecordingStorage()
    coordinator = MediaUploadCoordinator(storage, "nonprofit-media")
    request = UploadRequest(
        purpose="campaign_report",
        campaign_id="spring-drive",
        filename="Board Cut 01.mp4",
        size_bytes=40 * 1024 * 1024,
    )

    session = coordinator.start(request)

    assert session.object_key == "campaigns/spring-drive/campaign_report/Board-Cut-01.mp4"
    assert session.part_size_bytes == 16 * 1024 * 1024
    assert storage.signed_parts == [1, 2, 3]
