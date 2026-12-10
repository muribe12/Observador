import pandas as pd


RECEIVING_OFFERS = "Recepción de ofertas"
DESERTED = "Desierto"
STATUS_UNAVAILABLE = "Estado oficial no disponible"
VALID_PROCEDURE_NUMBER = r"^\d{4}[A-Z]{2}-\d+-\d+$"


def valid_procedure_numbers(values: pd.Series) -> pd.Series:
    """Boolean mask of real SICOP procedure numbers (e.g. 2025LD-000097-0003400001).

    Some source files contain rows from other reports whose "procedure number" is
    a line counter such as "1" or a header such as "Cantidad Solicitada".
    """
    return values.astype("string").str.match(VALID_PROCEDURE_NUMBER).fillna(False).astype(bool)


def parse_sicop_dates(values: pd.Series) -> pd.Series:
    """Parse SICOP dates that arrive as ISO (YYYY-MM-DD) or day-first (DD/MM/YYYY).

    ``pd.to_datetime`` infers a single format from the first rows, which leaves
    most day-first rows empty when a file mixes both styles.
    """
    text = values.astype("string").str.strip()
    parsed = pd.Series(pd.NaT, index=values.index, dtype="datetime64[ns]")

    is_iso = text.str.match(r"^\d{4}-\d{2}-\d{2}").fillna(False).astype(bool)
    is_day_first = text.str.match(r"^\d{2}/\d{2}/\d{4}").fillna(False).astype(bool)
    if is_iso.any():
        parsed.loc[is_iso] = pd.to_datetime(
            text[is_iso], format="ISO8601", errors="coerce"
        )
    if is_day_first.any():
        parsed.loc[is_day_first] = pd.to_datetime(
            text[is_day_first], format="mixed", dayfirst=True, errors="coerce"
        )
    return parsed


def classify_unawarded_status(
    close_dates: pd.Series,
    official_statuses: pd.Series | None = None,
    now: pd.Timestamp | None = None,
) -> pd.Series:
    """Prefer SICOP's official contest status and use dates only for active reception."""
    reference_time = (
        pd.Timestamp.now(tz="America/Costa_Rica").tz_localize(None)
        if now is None
        else pd.Timestamp(now)
    )
    if reference_time.tzinfo is not None:
        reference_time = reference_time.tz_localize(None)

    parsed_close_dates = parse_sicop_dates(close_dates)
    statuses = pd.Series(STATUS_UNAVAILABLE, index=close_dates.index, dtype="object")
    statuses.loc[parsed_close_dates.notna() & parsed_close_dates.ge(reference_time)] = (
        RECEIVING_OFFERS
    )

    if official_statuses is not None:
        official = (
            official_statuses.reindex(close_dates.index)
            .fillna("")
            .astype(str)
            .str.replace("\xa0", " ", regex=False)
            .str.strip()
        )
        statuses.loc[official.ne("")] = official.loc[official.ne("")]

    return statuses
