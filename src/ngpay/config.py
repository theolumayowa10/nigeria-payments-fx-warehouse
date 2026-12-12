"""Source registry and paths.

Every source the pipeline touches is declared here, so the README, the
manifest and the parsers all agree on one id per source. URLs were verified
live during the Step 1 audit (12 Dec 2026).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

CBN_BASE = "https://www.cbn.gov.ng"
NBS_NADA_BASE = "https://microdata.nigerianstat.gov.ng"


@dataclass(frozen=True)
class Source:
    source_id: str
    publisher: str
    description: str
    url: str
    fmt: str  # json | html | xlsx | zip
    terms: str


SOURCES: dict[str, Source] = {
    s.source_id: s
    for s in [
        Source(
            "cbn_qsb_index",
            "CBN",
            "Quarterly Statistical Bulletin catalogue (JSON behind /documents/QuarterlyStatbulletin.html)",
            f"{CBN_BASE}/api/GetQtrlyStatBulletin",
            "json",
            "CBN Legal Disclaimer: copying permitted with CBN stated as source; no amendment.",
        ),
        Source(
            "cbn_qsb_tables",
            "CBN",
            "Quarterly Statistical Bulletin combined statistical tables workbook (one per vintage)",
            f"{CBN_BASE}/Out/",  # concrete file URLs come from the index
            "xlsx",
            "CBN Legal Disclaimer: copying permitted with CBN stated as source; no amendment.",
        ),
        Source(
            "cbn_nfem_daily",
            "CBN",
            "Daily NFEM rates (JSON behind /rates/ExchRateByCurrency.html)",
            f"{CBN_BASE}/api/GetAllNFEM_Rates",
            "json",
            "CBN Legal Disclaimer: copying permitted with CBN stated as source; no amendment.",
        ),
        Source(
            "cbn_epayment_page",
            "CBN",
            "e-Payment statistics page (annual HTML tables)",
            f"{CBN_BASE}/PaymentsSystem/ePaymentStatistics.html",
            "html",
            "CBN Legal Disclaimer: copying permitted with CBN stated as source; no amendment.",
        ),
        Source(
            "nbs_cpi_catalog",
            "NBS",
            "NBS NADA catalogue page listing monthly CPI releases",
            f"{NBS_NADA_BASE}/index.php/catalog/154/related-materials",
            "html",
            "NBS terms of use not found; files are labelled 'Public use'. Cite NBS as source.",
        ),
        Source(
            "nbs_cpi_file",
            "NBS",
            "NBS CPI release file (xlsx tables, or zip of pdf+xlsx)",
            f"{NBS_NADA_BASE}/index.php/catalog/154/download/",
            "xlsx|zip",
            "NBS terms of use not found; files are labelled 'Public use'. Cite NBS as source.",
        ),
    ]
}


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("NGPAY_DATA_DIR", "data")))
    log_dir: Path = field(default_factory=lambda: Path(os.environ.get("NGPAY_LOG_DIR", "logs")))
    # Bulletin vintages to land besides the latest one, by refNo. Older vintages
    # let Step 3 measure revisions (we saw H1 2024 values revised by up to 0.2%).
    qsb_extra_vintages: tuple[str, ...] = ("stabull-2025-no4b", "stabull-2024-no4b")
    # NBS files: the last old-base workbook (full 1995-2024 history) plus the
    # most recent release (new base, history from Jan 2023).
    nbs_old_base_title: str = "December 2024 CPI Tables"
    nbs_rebase_doc_title: str = "Highlights of 2024 CPI Rebasing Results"
    request_pause_s: float = 1.0
    timeout_s: int = 120
    user_agent: str = "ngpay-etl/0.2 (public statistics research; python-requests)"

    @property
    def raw_dir(self) -> Path:
        return self.data_dir / "raw"

    @property
    def db_path(self) -> Path:
        return self.data_dir / "warehouse.db"  # landing, staging, core and mart layers in one file
