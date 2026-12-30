import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))

from helpers.biliup_ticket_images import fetch_ticket_images


def _completed(payload: dict, *, returncode: int = 0, stderr: str = "", prefix: str = ""):
    class Completed:
        pass

    completed = Completed()
    completed.returncode = returncode
    completed.stdout = prefix + json.dumps(payload, ensure_ascii=False)
    completed.stderr = stderr
    return completed


def test_fetch_ticket_images_downloads_and_writes_manifest(tmp_path: Path):
    output = tmp_path / "edit" / "ticket_assets"
    payload = {
        "itemId": "1004629",
        "outputDir": str(output),
        "total": 2,
        "downloadedCount": 2,
        "failedCount": 0,
        "downloaded": [
            {"label": "cover", "path": str(output / "01_cover.jpg")},
            {"label": "detail_01", "path": str(output / "03_detail_01.jpg")},
        ],
        "failed": [],
    }
    with patch("helpers.biliup_ticket_images._resolve_biliup", return_value="/usr/local/bin/biliup") as resolve, patch(
        "helpers.biliup_ticket_images.subprocess.run", return_value=_completed(payload)
    ) as run:
        result = fetch_ticket_images(
            "https://show.bilibili.com/platform/detail.html?id=1004629",
            str(output),
            binary="biliup",
        )

    resolve.assert_called_once_with("biliup")
    assert run.call_args.args[0] == [
        "/usr/local/bin/biliup",
        "goods",
        "ticket-images",
        "https://show.bilibili.com/platform/detail.html?id=1004629",
        "--output",
        str(output),
    ]
    assert result["downloadedCount"] == 2
    assert result["manifest"] == str(output / "ticket_images.json")
    manifest = json.loads((output / "ticket_images.json").read_text(encoding="utf-8"))
    assert manifest["downloaded"] == payload["downloaded"]
    assert "manifest" not in manifest


def test_fetch_ticket_images_passes_detail_only_and_list_only(tmp_path: Path):
    payload = {
        "itemId": "1004629",
        "detailOnly": True,
        "total": 1,
        "detailImages": ["https://example.com/detail.jpg"],
    }
    with patch("helpers.biliup_ticket_images._resolve_biliup", return_value="/usr/local/bin/biliup"), patch(
        "helpers.biliup_ticket_images.subprocess.run", return_value=_completed(payload)
    ) as run:
        result = fetch_ticket_images(
            "1004629",
            "",
            binary="biliup",
            detail_only=True,
            list_only=True,
        )

    assert result == payload
    assert run.call_args.args[0] == [
        "/usr/local/bin/biliup",
        "goods",
        "ticket-images",
        "1004629",
        "--detail-only",
        "--list-only",
    ]


def test_fetch_ticket_images_ignores_ansi_log_prefix(tmp_path: Path):
    output = tmp_path / "edit" / "ticket_assets"
    payload = {
        "itemId": "1004629",
        "outputDir": str(output),
        "total": 1,
        "downloadedCount": 1,
        "failedCount": 0,
        "downloaded": [{"label": "cover"}],
        "failed": [],
    }
    log_line = "\x1b[2m2026-12-30 10:00:00\x1b[0m \x1b[32m INFO\x1b[0m biliup_cli: 开始下载\n"
    with patch("helpers.biliup_ticket_images._resolve_biliup", return_value="/usr/local/bin/biliup"), patch(
        "helpers.biliup_ticket_images.subprocess.run",
        return_value=_completed(payload, prefix=log_line),
    ):
        assert fetch_ticket_images("1004629", str(output), binary="biliup")["downloadedCount"] == 1


def test_fetch_ticket_images_requires_absolute_output(tmp_path: Path):
    with pytest.raises(ValueError, match="绝对路径"):
        fetch_ticket_images("1004629", "ticket_assets", binary="biliup")


def test_fetch_ticket_images_rejects_empty_result(tmp_path: Path):
    output = tmp_path / "edit" / "ticket_assets"
    payload = {
        "itemId": "1004629",
        "outputDir": str(output),
        "total": 1,
        "downloadedCount": 0,
        "failedCount": 1,
        "downloaded": [],
        "failed": [{"url": "https://example.com/a.jpg", "error": "HTTP 403"}],
    }
    with patch("helpers.biliup_ticket_images._resolve_biliup", return_value="/usr/local/bin/biliup"), patch(
        "helpers.biliup_ticket_images.subprocess.run", return_value=_completed(payload)
    ):
        with pytest.raises(RuntimeError, match="全部下载失败"):
            fetch_ticket_images("1004629", str(output), binary="biliup")
    assert not (output / "ticket_images.json").exists()


def test_fetch_ticket_images_reports_unsupported_biliup(tmp_path: Path):
    output = tmp_path / "edit" / "ticket_assets"
    with patch("helpers.biliup_ticket_images._resolve_biliup", return_value="/usr/local/bin/biliup"), patch(
        "helpers.biliup_ticket_images.subprocess.run",
        return_value=_completed(
            {},
            returncode=2,
            stderr="error: unrecognized subcommand 'ticket-images'",
        ),
    ):
        with pytest.raises(RuntimeError, match="升级"):
            fetch_ticket_images("1004629", str(output), binary="biliup")
