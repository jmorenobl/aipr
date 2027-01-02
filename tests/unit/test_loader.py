"""Unit tests of folder loading: assets and prompt files are attached to steps."""

import os
from pathlib import Path

import pytest

from aipr.errors import ProcedureError
from aipr.loading.loader import load_folder

SOURCE = """Procedure p "P."

Start "Input." {
  text: string "The text."
  Next_Step ask
}

Task_Agent ask "Inline." {
  Read text
  Prompt assets/ask.md
  Use assets/config.json
  Produce tone: string "The tone."
  Next_Step end
}

End "Done." {
  Read tone
}
"""


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "ask.md").write_text("From file", encoding="utf-8")
    (tmp_path / "assets" / "config.json").write_text('{"q": 1}', encoding="utf-8")
    (tmp_path / "procedure.aip").write_text(SOURCE, encoding="utf-8")
    return tmp_path


def test_assets_are_keyed_by_name_without_extension(folder: Path) -> None:
    procedure, _ = load_folder(folder)
    assert procedure.step("ask").assets == (("config", '{"q": 1}'),)


def test_prompt_file_replaces_the_instruction(folder: Path) -> None:
    procedure, _ = load_folder(folder)
    assert procedure.step("ask").instruction == "From file"


def test_prompt_file_leaves_the_description_as_written(folder: Path) -> None:
    procedure, _ = load_folder(folder)
    assert procedure.step("ask").description == "Inline."


def test_two_steps_producing_the_same_key_on_one_path_are_duplicate_producers(
    folder: Path,
) -> None:
    source = SOURCE.replace(
        "  Next_Step end\n}\n\nEnd",
        '  Next_Step again\n}\n\nTask_Agent again "Again." {\n'
        '  Read tone\n  Produce tone: string "The tone."\n  Next_Step end\n}\n\nEnd',
    )
    (folder / "procedure.aip").write_text(source, encoding="utf-8")
    with pytest.raises(ProcedureError, match=r"procedure\.aip:18: error duplicate_producer"):
        load_folder(folder)


def test_missing_script_is_a_missing_file_error(tmp_path: Path) -> None:
    source = SOURCE.replace("Task_Agent ask", "Execute ask").replace(
        "  Prompt assets/ask.md\n  Use assets/config.json\n", "  Run_Script scripts/ask.py\n"
    )
    (tmp_path / "procedure.aip").write_text(source, encoding="utf-8")
    with pytest.raises(ProcedureError, match=r"missing_file: scripts/ask\.py is the Run_Script"):
        load_folder(tmp_path)


@pytest.mark.parametrize(
    ("name", "message"),
    [
        (
            "config.json",
            r":11: error missing_file: assets/config\.json is used in ask but the file",
        ),
        ("ask.md", r":10: error missing_file: assets/ask\.md is the Prompt of ask but the file"),
    ],
)
def test_missing_asset_is_a_missing_file_error(folder: Path, name: str, message: str) -> None:
    (folder / "assets" / name).unlink()
    with pytest.raises(ProcedureError, match=message):
        load_folder(folder)


def test_an_existing_file_outside_the_resource_directories_is_a_missing_file_error(
    folder: Path,
) -> None:
    source = SOURCE.replace("assets/ask.md", "procedure.aip")
    (folder / "procedure.aip").write_text(source, encoding="utf-8")
    with pytest.raises(ProcedureError, match=r"missing_file: procedure\.aip .* it is outside"):
        load_folder(folder)


NOT_UTF_8 = "Greet them at the café.\n".encode("latin-1")


@pytest.mark.parametrize(
    ("name", "message"),
    [
        ("ask.md", "procedure.aip:10: error unsupported: assets/ask.md is the Prompt of ask"),
        ("config.json", "procedure.aip:11: error unsupported: assets/config.json is used in ask"),
    ],
)
def test_a_prompt_file_or_asset_that_is_not_utf_8_is_unsupported(
    folder: Path, name: str, message: str
) -> None:
    (folder / "assets" / name).write_bytes(NOT_UTF_8)
    with pytest.raises(ProcedureError) as raised:
        load_folder(folder)
    assert str(raised.value) == (
        f"{message} but it is not UTF-8 text: aipr reads a prompt file and an asset as text"
    )


def test_the_first_file_that_is_not_utf_8_by_line_is_reported(folder: Path) -> None:
    (folder / "assets" / "ask.md").write_bytes(NOT_UTF_8)
    (folder / "assets" / "config.json").write_bytes(NOT_UTF_8)
    with pytest.raises(ProcedureError, match=r":10: error unsupported: assets/ask\.md"):
        load_folder(folder)


def test_a_missing_file_is_reported_before_one_that_is_not_utf_8(folder: Path) -> None:
    (folder / "assets" / "ask.md").write_bytes(NOT_UTF_8)
    (folder / "assets" / "config.json").unlink()
    with pytest.raises(ProcedureError, match=r":11: error missing_file: assets/config\.json"):
        load_folder(folder)


@pytest.mark.parametrize("path", ["references/names.txt", "scripts/names.py"])
def test_a_used_reference_or_script_that_is_not_utf_8_loads(folder: Path, path: str) -> None:
    (folder / path).parent.mkdir()
    (folder / path).write_bytes(NOT_UTF_8)
    source = SOURCE.replace("assets/config.json", path)
    (folder / "procedure.aip").write_text(source, encoding="utf-8")
    procedure, _ = load_folder(folder)
    assert procedure.step("ask").uses == (path,)


@pytest.mark.parametrize("newline", [b"\n", b"\r\n", b"\r"])
def test_a_procedure_that_is_not_utf_8_is_a_syntax_error_at_the_line_of_the_byte(
    folder: Path, newline: bytes
) -> None:
    source = SOURCE.replace('"The text."', '"A name, such as José."').encode("latin-1")
    (folder / "procedure.aip").write_bytes(source.replace(b"\n", newline))
    with pytest.raises(ProcedureError) as raised:
        load_folder(folder)
    assert str(raised.value) == (
        "procedure.aip:4: error syntax_error: expected UTF-8 text, got the byte 0xe9"
    )


def test_an_aipr_toml_that_is_not_utf_8_is_a_syntax_error(folder: Path) -> None:
    (folder / "aipr.toml").write_bytes("# The gates of the café.\n".encode("latin-1"))
    with pytest.raises(ProcedureError) as raised:
        load_folder(folder)
    assert str(raised.value) == (
        "aipr.toml: error syntax_error: expected UTF-8 text, got the byte 0xe9"
    )


def test_a_prompt_file_with_windows_line_endings_is_read_with_newlines(folder: Path) -> None:
    (folder / "assets" / "ask.md").write_bytes(b"One\r\nTwo\r\n")
    procedure, _ = load_folder(folder)
    assert procedure.step("ask").instruction == "One\nTwo\n"


def test_a_path_too_long_to_look_up_is_a_missing_file_error(folder: Path) -> None:
    source = SOURCE.replace("assets/ask.md", "assets/" + "a" * 5000)
    (folder / "procedure.aip").write_text(source, encoding="utf-8")
    with pytest.raises(ProcedureError, match="missing_file"):
        load_folder(folder)


def test_a_check_name_too_long_to_look_up_is_a_missing_file_error(folder: Path) -> None:
    (folder / "scripts").mkdir()
    check = "scripts/" + "c" * 5000 + ".py"
    (folder / "aipr.toml").write_text(f'[steps.ask]\nchecks = ["{check}"]\n', encoding="utf-8")
    with pytest.raises(ProcedureError, match=r"error missing_file: scripts/c+\.py"):
        load_folder(folder)


def test_an_aipr_toml_that_cannot_be_read_is_refused_by_name(
    folder: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (folder / "aipr.toml").write_text("", encoding="utf-8")
    read_bytes = Path.read_bytes

    def refuse_config(path: Path) -> bytes:
        if path.name == "aipr.toml":
            raise PermissionError
        return read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", refuse_config)
    with pytest.raises(ProcedureError) as caught:
        load_folder(folder)
    assert str(caught.value) == "aipr.toml: error missing_file: aipr.toml cannot be read"


def _refused_as_not_a_file(folder: Path) -> None:
    with pytest.raises(ProcedureError) as caught:
        load_folder(folder)
    assert str(caught.value) == "aipr.toml: error missing_file: aipr.toml is not a file"


def test_an_aipr_toml_that_is_a_directory_is_not_a_file(folder: Path) -> None:
    (folder / "aipr.toml").mkdir()
    _refused_as_not_a_file(folder)


def test_an_aipr_toml_that_is_a_fifo_is_refused_without_reading_it(folder: Path) -> None:
    os.mkfifo(folder / "aipr.toml")
    _refused_as_not_a_file(folder)


def test_an_aipr_toml_that_links_to_a_directory_is_not_a_file(folder: Path, tmp_path: Path) -> None:
    (tmp_path / "elsewhere").mkdir()
    (folder / "aipr.toml").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    _refused_as_not_a_file(folder)


def test_an_aipr_toml_that_links_to_nothing_is_not_a_file(folder: Path, tmp_path: Path) -> None:
    (folder / "aipr.toml").symlink_to(tmp_path / "nothing")
    _refused_as_not_a_file(folder)
