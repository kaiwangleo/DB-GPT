import pytest
from sqlalchemy.sql import sqltypes

from dbgpt_ext.datasource.rdbms.dialect.starrocks.sqlalchemy.datatype import (
    parse_sqltype,
)


@pytest.mark.parametrize(
    ("type_name", "expected_length"),
    [
        ("STRING", 1048576),
        ("string", 1048576),
        ("STRING(1048576)", 1048576),
        ("STRING(255)", 255),
    ],
)
def test_parse_string_as_varchar(type_name, expected_length):
    parsed = parse_sqltype(type_name)

    assert isinstance(parsed, sqltypes.VARCHAR)
    assert parsed.length == expected_length


def test_parse_string_with_invalid_length_uses_default(caplog):
    parsed = parse_sqltype("STRING(invalid)")

    assert isinstance(parsed, sqltypes.VARCHAR)
    assert parsed.length == 1048576
    assert "Could not parse STRING length" in caplog.text
