from datetime import datetime

import pytest

import sources


def test_ids_and_files_unique():
    ids = [s.id for s in sources.SOURCES]
    files = [s.file for s in sources.SOURCES]
    assert len(ids) == len(set(ids))
    assert len(files) == len(set(files))


def test_every_source_documented():
    for s in sources.SOURCES:
        assert s.url.startswith("https://") and s.title and s.publisher and s.license
        assert 1900 < s.vintage <= datetime.now().year
        assert s.sha256 is None or len(s.sha256) == 64


@pytest.mark.skipif(not (sources.RAW / sources.BY_ID["ibge_pib"].file).exists(), reason="raw/ ausente (CI)")
def test_age_warning():
    old = datetime(2030, 1, 1)
    msgs = [m for lvl, m in sources.verify(today=old) if lvl == "WARN" and "anos atrás" in m]
    assert any("ibge_pib" in m for m in msgs)
    assert not any(m.startswith("etopo") for m in msgs)  # dado estático não envelhece


def test_official_fetchers_target_latest_release():
    assert sources.BY_ID["ibge_pib"].official_url.endswith("/p/last")
    assert "periodo" in sources.BY_ID["ibge_malha"].official_url
