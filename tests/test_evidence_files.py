"""Supplier evidence files: PDF, PNG and JPEG only, recognised by their first bytes, and always
served as a download (#20)."""
from checkup import db
from checkup.main import MAX_UPLOAD

PDF = b"%PDF-1.7\n1 0 obj << /Type /Catalog >> endobj\n%%EOF\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
EXE = b"MZ\x90\x00" + b"\x00" * 60 + b"This program cannot be run in DOS mode."
HTML = b"<!DOCTYPE html><html><body><script>alert('hi')</script></body></html>"


def upload(client, name, data, mime="application/pdf", **extra):
    return client.post("/s/1/evidence", data={"kind": "cyber_essentials", **extra},
                       files={"file": (name, data, mime)})


def evidence_rows(q):
    return q("SELECT filename, stored_name FROM evidence WHERE stored_name IS NOT NULL")


def test_a_pdf_is_accepted_and_stored_as_pdf(client, q):
    r = upload(client, "Cyber Essentials 2026.pdf", PDF)
    assert r.status_code == 303 and r.headers["location"] == "/s/1#evidence"
    (filename, stored), = evidence_rows(q)
    assert filename == "Cyber_Essentials_2026.pdf" and stored.endswith(".pdf")
    assert (db.UPLOAD_DIR / stored).read_bytes() == PDF


def test_pictures_get_the_extension_of_what_they_are(client, q):
    upload(client, "photo.jpeg", PNG, "image/jpeg")  # really a PNG
    upload(client, "scan", JPEG, "application/octet-stream")  # no extension at all
    names = sorted(evidence_rows(q))
    assert [f for f, _ in names] == ["photo.png", "scan.jpg"]
    assert [s.rsplit(".", 1)[1] for _, s in names] == ["png", "jpg"]


def test_a_real_pdf_with_the_wrong_name_is_renamed(client, q):
    upload(client, "certificate.exe", PDF, "application/octet-stream")
    (filename, stored), = evidence_rows(q)
    assert filename == "certificate.exe.pdf" and stored.endswith(".pdf")


def refused(client, q, r, code=400):
    assert r.status_code == code
    assert "Something needs fixing" in r.text and 'role="alert"' in r.text
    assert evidence_rows(q) == [] and list(db.UPLOAD_DIR.iterdir()) == []
    assert q("SELECT COUNT(*) FROM audit WHERE record_type = 'evidence'")[0][0] == 0
    return r.text


def test_a_renamed_executable_is_refused_with_a_message(client, q):
    text = refused(client, q, upload(client, "certificate.pdf", EXE))
    assert "“certificate.pdf” isn&#39;t a type we accept" in text  # apostrophe escaped by the template
    assert "PDF" in text and "PNG or JPEG" in text


def test_html_disguised_as_a_pdf_is_refused(client, q):
    refused(client, q, upload(client, "restore-test.pdf", HTML))


def test_a_file_over_the_limit_is_refused_with_a_message(client, q):
    text = refused(client, q, upload(client, "big.pdf", b"%PDF-" + b"0" * MAX_UPLOAD), 413)
    assert "10 MB" in text


def test_evidence_without_a_file_still_works(client, q):
    r = client.post("/s/1/evidence", data={"kind": "cyber_essentials", "ref": "CE-0001"})
    assert r.status_code == 303
    assert q("SELECT COUNT(*) FROM evidence WHERE ref = 'CE-0001'")[0][0] == 1


def test_downloads_are_attachments_and_never_sniffed(client, q):
    upload(client, "ce.pdf", PDF)
    eid = q("SELECT MAX(id) FROM evidence")[0][0]
    r = client.get(f"/evidence/{eid}/file")
    assert r.status_code == 200 and r.content == PDF
    assert r.headers["content-disposition"].startswith("attachment;")
    assert 'filename="ce.pdf"' in r.headers["content-disposition"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["content-type"] == "application/pdf"


def test_an_older_file_of_unknown_type_downloads_as_plain_bytes(client, q):
    """Files stored before this check keep their original names; they still download safely."""
    (db.UPLOAD_DIR / "abc_page.html").write_bytes(HTML)
    with db.connect() as conn:
        eid = conn.execute("INSERT INTO evidence (supplier_id, kind, title, filename, stored_name, uploaded_at) "
                           "VALUES (1, 'cyber_essentials', 'Old', 'page.html', 'abc_page.html', ?)",
                           (db.now(),)).lastrowid
    r = client.get(f"/evidence/{eid}/file")
    assert r.headers["content-type"] == "application/octet-stream"
    assert r.headers["content-disposition"].startswith("attachment;")
    assert r.headers["x-content-type-options"] == "nosniff"
