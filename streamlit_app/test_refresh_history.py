import unittest
from unittest.mock import Mock, patch

import pandas as pd

import refresh_data


class HistoricalRefreshTests(unittest.TestCase):
    def test_preserves_latest_act_metadata_without_duplicating_totals(self):
        old = pd.DataFrame({
            "número de procedimiento": ["2020LA-000001-0015499999"] * 2,
            "no acto": ["1", "2"],
            "fecha adj firme": ["2020-02-01", "2020-03-01"],
            "desierto": ["S", "N"],
            "monto adjudicado api": [None, None],
        })
        new = pd.DataFrame({
            "número de procedimiento": [
                "2020LA-000001-0015499999", "2026LD-000001-0015499999",
            ],
            "no acto": [None, None],
            "fecha adj firme": ["2020-03-01", "2026-11-12"],
            "desierto": ["N", "N"],
            "descripción api": ["Original", "Nuevo"],
            "tipo procedimiento api": ["LA", "LD"],
            "monto adjudicado api": [100.0, 200.0],
        })

        result = refresh_data.merge_historical_adjudicaciones(old, new)

        self.assertEqual(len(result), 2)
        self.assertEqual(result["no acto"].iloc[0], "2")
        self.assertEqual(result["fecha adj firme"].iloc[0], "2020-03-01")
        self.assertEqual(result["desierto"].iloc[0], "N")
        self.assertEqual(result["monto adjudicado api"].sum(), 300.0)
        self.assertFalse(result["número de procedimiento"].duplicated().any())
        repeated = refresh_data.merge_historical_adjudicaciones(result, new)
        pd.testing.assert_frame_equal(repeated, result, check_dtype=False)

    def test_rejects_duplicate_procedure_totals(self):
        new = pd.DataFrame({"número de procedimiento": ["A", "A"]})
        with self.assertRaisesRegex(ValueError, "one row per procedure"):
            refresh_data.merge_historical_adjudicaciones(pd.DataFrame(), new)

    @patch("refresh_data.session.post")
    def test_rejects_truncated_awards_download(self, post):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {
            "content": [{"instCartelNo": "2026LD-000001-0015499999"}],
            "totalElements": 2,
            "number": 0,
            "last": True,
        }
        post.return_value = response
        with self.assertRaisesRegex(ValueError, "Incomplete SICOP awards"):
            refresh_data.download_api_adjudicaciones(
                "3014042058", "01/11/2026", "14/11/2026"
            )

    @patch.object(refresh_data, "download_api_adjudicaciones")
    def test_history_covers_every_day_including_leap_day(self, download):
        download.return_value = None
        refresh_data.download_api_adjudicaciones_history(
            "3014042058", "01/01/2020", "01/01/2021"
        )
        self.assertEqual(
            [call.args[1:] for call in download.call_args_list],
            [("01/01/2020", "30/12/2020"), ("31/12/2020", "01/01/2021")],
        )


if __name__ == "__main__":
    unittest.main()
