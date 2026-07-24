from unittest.mock import Mock, call

from garage_scanner.cli import (
    clear_diagnostic_trouble_codes,
    parse_arguments,
    read_diagnostic_trouble_codes,
)


def test_read_diagnostic_trouble_codes_displays_all_standard_code_groups(
    capsys: object,
) -> None:
    adapter = Mock()
    adapter.query_service.side_effect = [
        "43 01 13 00 00",
        "47 01 71 00 00",
        "4A 01 15 00 00",
    ]

    read_diagnostic_trouble_codes(adapter)

    output = capsys.readouterr().out
    assert "Stored DTCs" in output
    assert "P0113" in output
    assert "Pending DTCs" in output
    assert "P0171" in output
    assert "Permanent DTCs" in output
    assert "P0115" in output
    assert adapter.query_service.call_args_list == [
        call(0x03),
        call(0x07),
        call(0x0A),
    ]


def test_read_diagnostic_trouble_codes_displays_when_no_codes_are_found(
    capsys: object,
) -> None:
    adapter = Mock()
    adapter.query_service.side_effect = ["NO DATA", "NO DATA", "NO DATA"]

    read_diagnostic_trouble_codes(adapter)

    output = capsys.readouterr().out
    assert output.count("No codes found.") == 3


def test_read_diagnostic_trouble_codes_continues_after_a_query_error(
    capsys: object,
) -> None:
    adapter = Mock()
    adapter.query_service.side_effect = [
        "43 01",
        "47 01 71 00 00",
        "4A 01 15 00 00",
    ]

    read_diagnostic_trouble_codes(adapter)

    output = capsys.readouterr().out
    assert "Stored DTCs" in output
    assert "Error:" in output
    assert "Pending DTCs" in output
    assert "P0171" in output
    assert "Permanent DTCs" in output
    assert "P0115" in output


def test_parse_arguments_enables_dtc_clearing_only_with_explicit_option() -> None:
    arguments = parse_arguments(["--clear-dtcs"])

    assert arguments.clear_dtcs is True


def test_clear_diagnostic_trouble_codes_requires_confirmation(
    monkeypatch: object,
    capsys: object,
) -> None:
    adapter = Mock()
    monkeypatch.setattr("builtins.input", lambda _: "CANCEL")

    clear_diagnostic_trouble_codes(adapter)

    assert "cancelled" in capsys.readouterr().out
    adapter.query_service.assert_not_called()


def test_clear_diagnostic_trouble_codes_sends_mode_four_after_confirmation(
    monkeypatch: object,
    capsys: object,
) -> None:
    adapter = Mock()
    adapter.query_service.return_value = "44"
    monkeypatch.setattr("builtins.input", lambda _: "CLEAR")

    clear_diagnostic_trouble_codes(adapter)

    assert "cleared" in capsys.readouterr().out
    adapter.query_service.assert_called_once_with(0x04)
