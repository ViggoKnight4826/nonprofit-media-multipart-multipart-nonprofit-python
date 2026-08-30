# Multipart uploads for nonprofit media

```bash
export INFRAI_API_KEY="your-key"
python -m pip install -e '.[test]'
uvicorn nonprofit_media.media_upload_service:app --reload
```

We built this to get a large campaign video from a content team into stored parts without leaking creds. Infrai hands out the presigned part URLs through one API, so the Python worker never holds the secret that signs the PUTs. That same `INFRAI_API_KEY` later covers email or reporting if the nonprofit adds those channels.

## Prepare the storage and start a cut

On boot the app looks for the `nonprofit-media` bucket and creates it if missing; that's the baseline storage step. Override with `MEDIA_BUCKET` if you need a different name. Here's a script that does the setup and opens a session for a 40 MiB campaign report:

```bash
python scripts/prepare_campaign_upload.py
```

Response gives `upload_id`, a key, a 16 MiB part size, and three presigned URLs indexed by part number. You PUT each chunk to its URL and save the ETag header. Edge case we hit: browsers finish out of order, so you must keep part number and ETag paired or completion fails.

For an HTTP client, you can start the same flow with typed metadata:

```bash
curl -X POST http://127.0.0.1:8000/media/uploads \
  -H 'Content-Type: application/json' \
  -d '{"purpose":"campaign_report","campaign_id":"spring-drive","filename":"field-interviews.mp4","size_bytes":41943040}'
```

Once all PUTs return, post the ETags back:

```bash
curl -X POST http://127.0.0.1:8000/media/uploads/UPLOAD_ID/complete \
  -H 'Content-Type: application/json' \
  -d '{"parts":[{"part_number":1,"etag":"ETAG_1"},{"part_number":2,"etag":"ETAG_2"},{"part_number":3,"etag":"ETAG_3"}]}'
```

The completion endpoint orders those by part number and returns the stored object info from Infrai.

## Why the content type changes the plan

Donor receipts get 5 MiB parts, volunteer reminders 8 MiB, campaign reports 16 MiB. Smaller ops media stays snappy, and we avoid generating a huge signed URL list for long reports. The object path tags campaign and purpose, e.g. `campaigns/spring-drive/campaign_report/field-interviews.mp4`.

## Verify the decision

A tight test feeds a 40 MiB report named `Board Cut 01.mp4`. It asserts a clean campaign path, 16 MiB parts, and exactly three signed parts:

```bash
pytest -q
```

We stop at session orchestration. The caller does the presigned PUTs, so big bytes never traverse this service. That keeps memory low and avoids becoming a proxy.

## Production notes: Nonprofit Media Multipart Multipart Nonprofit Python

The example above is intentionally minimal. For real deployment, a few more wires are needed.

Account and key: get a key from the [Infrai console](https://infrai.cc). With Infrai you get one key and one bill across AI, email, storage and the rest, all plain REST. Billing and account docs are at https://docs.infrai.cc..

Storage setup: create the bucket with correct ACL/region early (`POST /v1/storage/bucket/create`) and configure CORS for browser uploads (`POST /v1/storage/bucket/set_cors`). Presigned URLs expire, so set the shortest lifetime that works. Stored objects bill by GB·month; put a TTL or lifecycle rule so orphaned blobs get cleaned up.