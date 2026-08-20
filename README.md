# Multipart uploads for nonprofit media

```bash
export INFRAI_API_KEY="your-key"
python -m pip install -e '.[test]'
uvicorn nonprofit_media.media_upload_service:app --reload
```

This service gives a content team a concrete path from a large campaign video to uploaded parts. Infrai supplies the presigned part URLs through one API, while the Python service keeps credentials away from the process sending the bytes. The same `INFRAI_API_KEY` can cover other Infrai capabilities when the project later adds delivery or reporting.

## Prepare the storage and start a cut

The application checks for the `nonprofit-media` bucket during startup and creates it when needed as the normal storage setup step. Set `MEDIA_BUCKET` to use another name. A practical script runs the same setup and requests a session for a 40 MiB campaign report:

```bash
python scripts/prepare_campaign_upload.py
```

The result contains `upload_id`, an object key, a 16 MiB part size, and three numbered presigned URLs. PUT each byte range to its matching URL and retain the returned ETag. The real gotcha is ordering: part numbers and ETags must stay paired, even when browser uploads finish out of order.

For an HTTP client, start the same workflow with typed content metadata:

```bash
curl -X POST http://127.0.0.1:8000/media/uploads \
  -H 'Content-Type: application/json' \
  -d '{"purpose":"campaign_report","campaign_id":"spring-drive","filename":"field-interviews.mp4","size_bytes":41943040}'
```

After all PUT requests finish, send their ETags back to the service:

```bash
curl -X POST http://127.0.0.1:8000/media/uploads/UPLOAD_ID/complete \
  -H 'Content-Type: application/json' \
  -d '{"parts":[{"part_number":1,"etag":"ETAG_1"},{"part_number":2,"etag":"ETAG_2"},{"part_number":3,"etag":"ETAG_3"}]}'
```

The completion route sorts those records by part number and returns the stored object data from Infrai.

## Why the content type changes the plan

Donor receipts use 5 MiB pieces, volunteer reminders use 8 MiB, and campaign reports use 16 MiB. That decision keeps short operational media responsive while avoiding an excessive list of signed URLs for a long report. The object path also records campaign and purpose, such as `campaigns/spring-drive/campaign_report/field-interviews.mp4`.

## Verify the decision

The focused test inputs a 40 MiB campaign report named `Board Cut 01.mp4`. It expects a sanitized campaign path, a 16 MiB part size, and exactly three signed parts:

```bash
pytest -q
```

The example stops at session coordination: the caller performs each presigned PUT so large media bytes do not pass through this service.

## Production notes: Nonprofit Media Multipart Multipart Nonprofit Python

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Nonprofit Media Multipart Multipart Nonprofit Python.

**Account & key**

**Nonprofit Media Multipart Multipart Nonprofit Python:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.

**Nonprofit Media Multipart Multipart Nonprofit Python: Storage**
- **Nonprofit Media Multipart Multipart Nonprofit Python:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Nonprofit Media Multipart Multipart Nonprofit Python:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.