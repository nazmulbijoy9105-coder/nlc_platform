import hashlib
import http.client
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import MagicMock, patch

from tools import acquire_85_rule_source_artifacts as capture


class SourceAcquisitionTests(unittest.TestCase):
    url = "https://www.dpp.gov.bd/gazette.pdf"
    item = {"url": url, "source_id": "issuer-test"}
    data = b"%PDF-1.7\nfixture\n%%EOF\n"

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        opener_patch = patch.object(capture, "build_issuer_opener")
        self.opener = opener_patch.start().return_value
        self.addCleanup(opener_patch.stop)
        sleep_patch = patch.object(capture.time, "sleep")
        self.sleep = sleep_patch.start()
        self.addCleanup(sleep_patch.stop)

    def response(self, length, data=None):
        response = MagicMock()
        response.__enter__.return_value = response
        response.geturl.return_value = self.url
        response.status = 200
        response.headers = Message()
        response.headers["Content-Type"] = "application/pdf"
        if length is not None:
            response.headers["Content-Length"] = str(length)
        response.read.return_value = self.data if data is None else data
        return response

    def test_complete_response_is_archived_with_exact_bytes(self):
        self.opener.open.return_value = self.response(len(self.data))
        row = capture.acquire(self.item, self.root)
        path = self.root / row["artifact_path"]
        self.assertEqual(row["status"], "BYTES_CAPTURED_NOT_LEGALLY_AUTHENTICATED")
        self.assertEqual(row["sha256"], hashlib.sha256(self.data).hexdigest())
        self.assertEqual(row["bytes"], len(self.data))
        self.assertEqual(row["final_url"], self.url)
        self.assertEqual(path.read_bytes(), self.data)
        self.assertEqual(list(path.parent.iterdir()), [path])

    def test_short_response_is_retried_and_never_written(self):
        self.opener.open.return_value = self.response(len(self.data) + 1)
        row = capture.acquire(self.item, self.root)
        self.assertEqual(row["status"], "REJECTED_INCOMPLETE_RESPONSE")
        self.assertEqual(row["attempts"], capture.MAX_ATTEMPTS)
        self.assertEqual(self.opener.open.call_count, capture.MAX_ATTEMPTS)
        self.assertEqual(self.sleep.call_count, capture.MAX_ATTEMPTS - 1)
        self.assertNotIn("sha256", row)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_connection_reset_retries_full_budget(self):
        self.opener.open.side_effect = OSError("connection reset by peer")
        row = capture.acquire(self.item, self.root)
        self.assertEqual(row["status"], "DOWNLOAD_FAILED")
        self.assertEqual(row["attempts"], capture.MAX_ATTEMPTS)
        self.assertEqual(self.opener.open.call_count, capture.MAX_ATTEMPTS)
        self.assertEqual(self.sleep.call_count, capture.MAX_ATTEMPTS - 1)
        self.assertNotIn("sha256", row)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_incomplete_chunked_response_can_recover_on_retry(self):
        truncated = self.response(None)
        truncated.headers["Transfer-Encoding"] = "chunked"
        truncated.read.side_effect = http.client.IncompleteRead(b"partial", 8)
        self.opener.open.side_effect = [truncated, self.response(len(self.data))]
        row = capture.acquire(self.item, self.root)
        self.assertEqual(row["attempts"], 2)
        self.assertEqual((self.root / row["artifact_path"]).read_bytes(), self.data)

    def test_ambiguous_content_length_is_rejected(self):
        response = self.response(len(self.data))
        response.headers["Content-Length"] = "999"
        self.opener.open.return_value = response
        row = capture.acquire(self.item, self.root)
        self.assertEqual(row["status"], "REJECTED_INVALID_CONTENT_LENGTH")
        response.read.assert_not_called()
        self.assertEqual(list(self.root.iterdir()), [])

    def test_html_error_page_is_not_captured_as_pdf(self):
        html = b"<html>Service temporarily unavailable</html>"
        self.opener.open.return_value = self.response(len(html), html)
        row = capture.acquire(self.item, self.root)
        self.assertEqual(row["status"], "REJECTED_NON_PDF_RESPONSE")
        self.assertEqual(list(self.root.iterdir()), [])

    def test_nonofficial_redirect_is_rejected_without_retry(self):
        redirected_url = "https://unverified.example/gazette.pdf"
        self.opener.open.side_effect = capture.RejectedIssuerRedirect(
            redirected_url, 302, "Rejected issuer redirect", Message(), None
        )
        row = capture.acquire(self.item, self.root)
        self.assertEqual(row["status"], "REJECTED_REDIRECT_HOST")
        self.assertEqual(row["final_url"], redirected_url)
        self.assertEqual(self.opener.open.call_count, 1)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_failed_publication_preserves_existing_artifact(self):
        path = self.root / "existing.pdf"
        path.write_bytes(b"previous evidence")
        with patch.object(Path, "replace", side_effect=OSError("fixture write failure")):
            with self.assertRaises(OSError):
                capture.write_atomically(path, self.data)
        self.assertEqual(path.read_bytes(), b"previous evidence")
        self.assertEqual(list(self.root.iterdir()), [path])


    def test_official_rjsc_form_and_ebrs_hosts_are_allowlisted(self):
        urls = (
            "https://roc.gov.bd/forms/form-ix.pdf",
            "https://app.roc.gov.bd/Guidlines/Download/Form%20VI.htm",
            "https://app1.roc.gov.bd/Guidlines/Download/rf_form_xviii.html",
            "https://ebrs.roc.gov.bd/public/faqs",
            "https://rjsc.gov.bd/forms",
            "https://docs.rjsc.gov.bd/",
        )
        for url in urls:
            with self.subTest(url=url):
                self.assertTrue(capture.allowed_issuer_url(url))
