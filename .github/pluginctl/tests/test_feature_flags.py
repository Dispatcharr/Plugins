from datetime import date, datetime

import pytest

from pluginctl import feature_flags, utils


def test_boolean_flags():
    assert utils.feature_enabled(True)
    assert not utils.feature_enabled(False)


def test_date_flag_boundary():
    flag = feature_flags.DJANGO_ROUTE_BLOCKING
    assert not utils.feature_enabled(flag, today=date(2027, 1, 31))
    assert utils.feature_enabled(flag, today=date(2027, 2, 1))


@pytest.mark.parametrize("flag", [1, None, datetime(2027, 2, 1)])
def test_invalid_flags_fail(flag):
    with pytest.raises(TypeError):
        utils.feature_enabled(flag)


@pytest.mark.parametrize("flag", ["invalid", "20270201", "2027-02-30"])
def test_invalid_dates_fail(flag):
    with pytest.raises(ValueError):
        utils.feature_enabled(flag)
