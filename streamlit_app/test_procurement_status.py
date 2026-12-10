import unittest
from datetime import datetime
from pathlib import Path

import pandas as pd

from procurement_status import (
    DESERTED,
    RECEIVING_OFFERS,
    STATUS_UNAVAILABLE,
    classify_unawarded_status,
    parse_sicop_dates,
    valid_procedure_numbers,
)
from refresh_data import (
    contest_status_windows,
    drop_malformed_rows,
    normalize_contest_status_rows,
)


class ClassifyUnawardedStatusTests(unittest.TestCase):
    def test_parses_mixed_iso_and_day_first_dates_without_swapping_day_and_month(self):
        values = pd.Series([
            "2026-05-12 10:00:00",
            "03/10/2026 11:30:00",
            "25/11/2025 09:15:00",
            "12/05/2026",
            None,
            "texto invalido",
        ])

        result = parse_sicop_dates(values)

        self.assertEqual(result.iloc[0], pd.Timestamp("2026-05-12 10:00:00"))
        self.assertEqual(result.iloc[1], pd.Timestamp("2026-10-03 11:30:00"))
        self.assertEqual(result.iloc[2], pd.Timestamp("2025-11-25 09:15:00"))
        self.assertEqual(result.iloc[3], pd.Timestamp("2026-05-12"))
        self.assertTrue(result.iloc[4:].isna().all())

    def test_parse_accepts_datetime_values(self):
        values = pd.Series([pd.Timestamp("2026-05-12 10:00:00"), pd.NaT])

        result = parse_sicop_dates(values)

        self.assertEqual(result.iloc[0], pd.Timestamp("2026-05-12 10:00:00"))
        self.assertTrue(pd.isna(result.iloc[1]))

    def test_valid_procedure_numbers_exclude_rows_from_other_reports(self):
        values = pd.Series([
            "2025LD-000097-0003400001", "2019LN-000011-0015499999",
            "1", "Cantidad Solicitada", None, "20200300138",
        ])

        self.assertEqual(
            valid_procedure_numbers(values).tolist(),
            [True, True, False, False, False, False],
        )

    def test_extractor_drops_rows_from_misaligned_report_blocks(self):
        frame = pd.DataFrame({
            "no sicop": ["20190801236", "Det Proveedores Adj", "No Acto", "525976"],
            "número de procedimiento": [
                "2019LA-000010-0003400001", None, "No Cartel", "20200300138",
            ],
        })

        result = drop_malformed_rows(frame, Path("3014042053_adjudicaciones.parquet"))

        self.assertEqual(result["no sicop"].tolist(), ["20190801236"])

    def test_extractor_keeps_tables_without_a_procedure_key(self):
        frame = pd.DataFrame({"x": [1, 2]})

        result = drop_malformed_rows(frame, Path("3014042053_aclaraciones.parquet"))

        self.assertEqual(len(result), 2)

    def test_day_first_close_date_in_the_future_is_receiving_offers(self):
        result = classify_unawarded_status(
            pd.Series(["03/10/2026 15:00:00", "25/11/2025 10:00:00"]),
            now=pd.Timestamp("2026-10-02 14:22:13"),
        )

        self.assertEqual(result.iloc[0], RECEIVING_OFFERS)
        self.assertEqual(result.iloc[1], STATUS_UNAVAILABLE)
    def test_status_windows_overlap_and_respect_api_limit(self):
        start, end = datetime(2020, 1, 1), datetime(2026, 10, 2)

        windows = list(contest_status_windows(start, end))

        self.assertEqual(windows[0][0], start)
        self.assertEqual(windows[-1][1], end)
        for (_, previous_end), (next_start, _) in zip(windows, windows[1:]):
            self.assertGreaterEqual((previous_end - next_start).days, 30)
        for window_start, window_end in windows:
            self.assertLessEqual((window_end - window_start).days, 360)

    def test_normalizes_official_sicop_contest_status(self):
        result = normalize_contest_status_rows(
            [
                {
                    "instCartelNo": "2026PX-000247-0015499999",
                    "cartelNo": "20260502248",
                    "cartelStat": "Acto Final en Firme",
                    "cartelNm": "SERVICIO DE REPARACION",
                    "cartelInstCd": "3014042058",
                    "regDt": "2026-05-25T10:46:52",
                    "openbidDt": "2026-05-28T11:01:00",
                }
            ]
        )

        self.assertEqual(
            result.loc[0, "número procedimiento"],
            "2026PX-000247-0015499999",
        )
        self.assertEqual(result.loc[0, "estado concurso"], "Acto Final en Firme")

    def test_uses_dates_only_to_identify_active_reception(self):
        close_dates = pd.Series(
            {
                "receiving": "2026-10-03 10:00:00",
                "expired": "2025-11-28 10:00:00",
                "missing": None,
            }
        )

        result = classify_unawarded_status(
            close_dates,
            now=pd.Timestamp("2026-10-02 14:22:13"),
        )

        self.assertEqual(result["receiving"], RECEIVING_OFFERS)
        self.assertEqual(result["expired"], STATUS_UNAVAILABLE)
        self.assertEqual(result["missing"], STATUS_UNAVAILABLE)

    def test_official_sicop_status_takes_precedence_over_date(self):
        close_dates = pd.Series(
            {
                "2026PX-000247-0015499999": "2026-05-28 11:00:00",
                "2025LD-000097-0003400001": "2025-11-28 10:00:00",
                "still_open": "2026-10-03 10:00:00",
            }
        )
        official_statuses = pd.Series(
            {
                "2026PX-000247-0015499999": "Acto Final en Firme",
                "2025LD-000097-0003400001": "Desierto",
                "still_open": None,
            }
        )

        result = classify_unawarded_status(
            close_dates,
            official_statuses=official_statuses,
            now=pd.Timestamp("2026-10-02 14:22:13"),
        )

        self.assertEqual(
            result["2026PX-000247-0015499999"],
            "Acto Final en Firme",
        )
        self.assertEqual(result["2025LD-000097-0003400001"], DESERTED)
        self.assertEqual(result["still_open"], RECEIVING_OFFERS)

    def test_accepts_timezone_aware_reference_time(self):
        result = classify_unawarded_status(
            pd.Series(["2026-10-02 15:00:00"]),
            now=pd.Timestamp("2026-10-02 14:22:13", tz="America/Costa_Rica"),
        )

        self.assertEqual(result.iloc[0], RECEIVING_OFFERS)


if __name__ == "__main__":
    unittest.main()
