"""Tests for the web API's input checks. No scans or model are needed."""
import pytest
from fastapi.testclient import TestClient

from web.backend.app import CASE_ID, app

client = TestClient(app)


@pytest.mark.parametrize("case_id", ["BRATS_001", "BRATS_484", "upload_0123456789ab"])
def test_case_id_accepts_valid(case_id):
    assert CASE_ID.fullmatch(case_id)


@pytest.mark.parametrize("case_id", [
    "../../etc/passwd", "BRATS_01", "BRATS_0001", "brats_001", "BRATS_001/../x",
    "upload_0123456789AB",      # upper-case hex is not what uuid4().hex makes
    "upload_0123456789a",       # too short
    "upload_0123456789abc",     # too long
    "BRATS_001.nii.gz", "", " BRATS_001", "BRATS_001\n",
])
def test_case_id_rejects_invalid(case_id):
    assert not CASE_ID.fullmatch(case_id)       # the API uses fullmatch


@pytest.mark.parametrize("path", [
    "/api/cases/not_a_case/summary",
    "/api/cases/BRATS_001%0A/summary",          # trailing newline
    "/api/cases/not_a_case/volumes/flair.nii.gz",
    "/api/cases/not_a_case/scene/mri.bin",
    "/api/cases/BRATS_001/scene/secret.bin",    # unknown scene kind
])
def test_bad_case_ids_get_400(path):
    assert client.get(path).status_code == 400


def test_encoded_slashes_never_reach_a_handler():
    # %2F is decoded before routing, so "../.." no longer matches any route: 404, never a file
    assert client.get("/api/cases/..%2F..%2Fsecret/summary").status_code == 404


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json()["status"] == "ok"


def test_upload_rejects_wrong_extension():
    r = client.post("/api/upload", files={"file": ("notes.txt", b"hello", "text/plain")})
    assert r.status_code == 400
