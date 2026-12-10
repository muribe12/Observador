import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import requests

import sicop_portal_exports as portal


class PortalExportTests(unittest.TestCase):
    def job(self):
        return {
            "report_id": 123, "confirm_id": "456", "report_type": "SV_CONT_0015",
            "dataset": "ordenes_pedido", "year": 2026,
        }

    @patch("sicop_portal_exports.session.post")
    def test_rejected_confirmation_does_not_download_or_retry(self, post):
        response = Mock()
        response.raise_for_status.side_effect = requests.HTTPError("rejected")
        post.return_value = response
        with patch.object(portal.session, "get") as get:
            with self.assertRaises(requests.HTTPError):
                portal.confirm_and_download(self.job(), "test-code")
        self.assertEqual(post.call_count, 1)
        get.assert_not_called()

    @patch("sicop_portal_exports.session.get")
    @patch("sicop_portal_exports.session.post")
    def test_resumes_verified_report_and_accepts_plain_csv(self, post, get):
        status = Mock(text="")
        post.return_value = status
        download = Mock(content=b"\xef\xbb\xbfheader;column\n1;2\n")
        download.headers = {"Content-Type": "application/octet-stream"}
        get.return_value = download
        with tempfile.TemporaryDirectory() as folder, patch.object(portal, "OUTPUT", Path(folder)):
            path = portal.confirm_and_download(self.job(), None)
            self.assertEqual(path.read_bytes(), download.content)
            metadata = json.loads((Path(folder) / "123_request.json").read_text())
            self.assertEqual(metadata["status"], "downloaded")
            self.assertNotIn("code", metadata)
            self.assertNotIn("email", metadata)
        self.assertTrue(post.call_args.args[0].endswith("coReport/checkDownload"))

    @patch("sicop_portal_exports.session.get")
    @patch("sicop_portal_exports.session.post")
    def test_html_is_not_a_successful_download(self, post, get):
        post.return_value = Mock(text="")
        get.return_value = Mock(
            content=b"<html>not available</html>", headers={"Content-Type": "text/html"}
        )
        with self.assertRaisesRegex(RuntimeError, "HTML"):
            portal.confirm_and_download(self.job(), None)

    @patch.object(portal, "post_json")
    def test_request_persists_handles_but_not_email_or_code(self, post_json):
        post_json.side_effect = [
            {"status": "V", "reportId": 123}, {"confirmId": "456"},
        ]
        with tempfile.TemporaryDirectory() as folder, patch.object(portal, "OUTPUT", Path(folder)):
            result = portal.request_export("contratos", 2026, "test@example.invalid", True)
            serialized = (Path(folder) / "123_request.json").read_text()
            self.assertNotIn("test@example.invalid", serialized)
            self.assertEqual(result["scope"], "national")
            self.assertNotIn("instRegNo", result["filters"])
            self.assertEqual(result["status"], "awaiting_verification")


if __name__ == "__main__":
    unittest.main()
