import os
import time
from typing import Any
from urllib.parse import quote

import httpx


class InfraiError(Exception):
    def __init__(self, code: str, details: dict[str, Any], status_code: int) -> None:
        super().__init__(details.get("message") or code)
        self.code = code
        self.details = details
        self.status_code = status_code


class InfraiClient:
    base_url = "https://api.infrai.cc"

    def __init__(self, api_key: str | None = None, retries: int = 3) -> None:
        self.api_key = api_key or os.getenv("INFRAI_API_KEY")
        self.retries = retries

    def _call(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self.api_key:
            raise RuntimeError("Set INFRAI_API_KEY before calling Infrai")
        for attempt in range(self.retries + 1):
            response = httpx.request(
                method=method,
                url=self.base_url + path,
                headers={"Authorization": f"Bearer {self.api_key}"},
                json=body,
                timeout=30.0,
            )
            try:
                envelope = response.json()
            except ValueError:
                response.raise_for_status()
                raise RuntimeError("Infrai returned a non-JSON response")

            if response.status_code == 429 and attempt < self.retries:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else 0.5 * (2**attempt)
                time.sleep(delay)
                continue
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(error.get("code", "INFRAI_ERROR"), error, response.status_code)
            if response.status_code >= 500:
                response.raise_for_status()
            return envelope.get("data") or {}
        raise RuntimeError("Retry budget exhausted")

    # The dotted labels keep calls easy to compare with the public capability names.
    def create_bucket(self, name: str) -> dict[str, Any]:
        """infrai.storage.bucket.create"""
        return self._call("POST", "/v1/storage/bucket/create", {"name": name})

    def get_bucket(self, name: str) -> dict[str, Any]:
        """infrai.storage.bucket.get"""
        return self._call("GET", f"/v1/storage/bucket/get/{quote(name, safe='')}")

    def create_multipart(self, bucket: str, key: str) -> dict[str, Any]:
        """infrai.storage.multipart.create"""
        return self._call(
            "POST",
            f"/v1/storage/multipart/create/{quote(bucket, safe='')}",
            {"key": key},
        )

    def presign_part(self, upload_id: str, part_number: int) -> dict[str, Any]:
        """infrai.storage.multipart.presign_part"""
        return self._call(
            "POST",
            f"/v1/storage/multipart/presign_part/{quote(upload_id, safe='')}/{part_number}",
        )

    def complete_multipart(self, upload_id: str, parts: list[dict[str, Any]]) -> dict[str, Any]:
        """infrai.storage.multipart.complete"""
        return self._call(
            "POST",
            f"/v1/storage/multipart/complete/{quote(upload_id, safe='')}",
            {"parts": parts},
        )
