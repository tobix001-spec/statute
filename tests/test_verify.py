"""Source-verifier tests with a fake network (httpx.MockTransport) — no internet needed."""
import httpx

import statute.verify as V

PASSAGE = {"chunk_id": "test#1", "source_url": "https://www.legislation.gov.uk/uksi/2099/1/regulation/3",
           "content": "A person who contravenes a direction under these Regulations commits an offence."}
XML = (b'<Legislation xmlns:dct="http://purl.org/dc/terms/"><dct:valid>2024-01-01</dct:valid>'
       b"<P>A person who contravenes a direction under these Regulations commits an offence.</P></Legislation>")


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_timeout_twice_gives_unavailable_and_is_not_cached(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "CACHE", tmp_path / "cache.json")
    monkeypatch.setattr(V.time, "sleep", lambda s: None)
    calls = []

    def always_timeout(request):
        calls.append(1)
        raise httpx.ReadTimeout("slow", request=request)

    result = V.check_source(PASSAGE, client(always_timeout))
    assert result["status"] == "unavailable" and result["error"] == "ReadTimeout"
    assert len(calls) == 2                                   # tried, then retried once
    assert not (tmp_path / "cache.json").exists()            # failures are not cached


def test_matching_source_is_verified_with_version_date(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "CACHE", tmp_path / "cache.json")
    monkeypatch.setattr(V.time, "sleep", lambda s: None)
    result = V.check_source(PASSAGE, client(lambda request: httpx.Response(200, content=XML)))
    assert result["status"] == "verified" and result["version_date"] == "2024-01-01"


def test_made_version_falls_back_to_made_date():
    from lxml import etree
    made = (b'<Legislation xmlns:ukm="http://www.legislation.gov.uk/namespaces/metadata">'
            b'<ukm:Made Date="2020-11-30"/></Legislation>')
    assert V._version(etree.fromstring(made)) == ("2020-11-30", "as made")


def test_explanatory_note_is_not_law(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "CACHE", tmp_path / "cache.json")
    monkeypatch.setattr(V.time, "sleep", lambda s: None)
    note = PASSAGE | {"chunk_id": "test#2", "source_url": "https://www.legislation.gov.uk/uksi/2099/1/note"}
    assert V.check_source(note, client(lambda request: httpx.Response(200, content=XML)))["status"] == "not_law"
