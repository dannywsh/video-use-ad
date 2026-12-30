#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通过 biliup goods ticket-images 下载票务项目的官方图片素材。"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path


def _resolve_biliup(binary: str) -> str:
    """解析 biliup 可执行文件路径。

    输入：命令名或可执行文件路径。返回：可执行路径；找不到时抛出错误。
    """
    resolved = shutil.which(binary) or (binary if Path(binary).is_file() else None)
    if not resolved:
        raise FileNotFoundError(
            f"找不到 biliup 可执行文件：{binary}。请用 --biliup-bin 指定 Release 二进制路径。"
        )
    return resolved


def _parse_json_output(stdout: str) -> dict:
    """从 biliup 输出中解析 JSON 对象。

    输入：biliup 标准输出（可能含 ANSI 颜色或日志前缀）。返回：解析后的对象。
    """
    clean = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", stdout)
    start = min(
        (pos for pos in (clean.find("{"), clean.find("[")) if pos != -1),
        default=-1,
    )
    if start == -1:
        raise RuntimeError("biliup goods ticket-images 没有返回有效 JSON")
    try:
        result = json.loads(clean[start:])
    except json.JSONDecodeError as exc:
        raise RuntimeError("biliup goods ticket-images 没有返回有效 JSON") from exc
    if not isinstance(result, dict):
        raise RuntimeError("biliup goods ticket-images 返回了非对象结果")
    return result


def _write_manifest(result: dict, output_dir: Path) -> Path:
    """将下载结果写入输出目录的 ticket_images.json 清单。

    输入：biliup 返回的下载结果和输出目录。返回：清单文件路径。
    """
    manifest = output_dir / "ticket_images.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return manifest


def fetch_ticket_images(
    source: str,
    output: str,
    *,
    binary: str,
    detail_only: bool = False,
    list_only: bool = False,
) -> dict:
    """调用 biliup goods ticket-images 下载票务官方图片。

    输入：票务链接或项目 ID、输出目录、biliup 二进制名及仅详情/仅列表标志。
    返回：biliup 返回的 JSON 结果；下载模式会在输出目录写入 ticket_images.json 清单。
    """
    if not source.strip():
        raise ValueError("票务链接或项目 ID 不能为空。")
    if not list_only and not output:
        raise ValueError("下载票务图片时必须提供 --output 目录。")
    output_dir: Path | None = None
    command = [
        _resolve_biliup(binary),
        "goods",
        "ticket-images",
        source.strip(),
    ]
    if output:
        output_dir = Path(output).expanduser()
        if not list_only and not output_dir.is_absolute():
            raise ValueError("--output 必须是 <edit> 下的绝对路径。")
        command.extend(["--output", str(output_dir)])
    if detail_only:
        command.append("--detail-only")
    if list_only:
        command.append("--list-only")
    completed = subprocess.run(command, capture_output=True, text=True, check=False)
    if completed.returncode != 0:
        detail = completed.stderr.strip() or completed.stdout.strip()
        hint = ""
        if "ticket-images" in detail or "unrecognized subcommand" in detail:
            hint = "（当前 biliup 可能不支持票务图片下载，请升级到包含 goods ticket-images 的版本）"
        raise RuntimeError(
            f"biliup goods ticket-images 失败（退出码 {completed.returncode}）：{detail}{hint}"
        )
    result = _parse_json_output(completed.stdout)
    if list_only:
        return result
    total = result.get("total")
    downloaded = result.get("downloadedCount")
    if not isinstance(total, int) or not isinstance(downloaded, int):
        raise RuntimeError("biliup goods ticket-images 返回缺少 total/downloadedCount")
    if total == 0:
        raise RuntimeError("票务详情未返回可下载的图片素材")
    if downloaded == 0:
        raise RuntimeError(
            f"票务图片全部下载失败（total={total}, failed={result.get('failedCount', 0)}）"
        )
    resolved_output = Path(str(result.get("outputDir") or output_dir))
    manifest = _write_manifest(result, resolved_output)
    result["manifest"] = str(manifest)
    return result


def main() -> int:
    """解析命令行参数并下载票务官方图片。

    输入：命令行中的票务来源、输出目录、筛选标志和 biliup 二进制路径。返回：进程退出码。
    """
    parser = argparse.ArgumentParser(description="通过 biliup goods ticket-images 下载票务官方图片")
    parser.add_argument("source", help="票务详情页 URL（show.bilibili.com）或纯数字项目 ID")
    parser.add_argument("--output", help="输出目录，必须是 <edit> 下的绝对路径")
    parser.add_argument("--detail-only", action="store_true", help="仅下载详情长图")
    parser.add_argument("--list-only", action="store_true", help="仅打印素材 URL 清单，不下载")
    parser.add_argument(
        "--biliup-bin",
        default=os.environ.get("BILIUP_BIN", "biliup"),
        help="biliup Release 二进制路径",
    )
    args = parser.parse_args()
    try:
        result = fetch_ticket_images(
            args.source,
            args.output or "",
            binary=args.biliup_bin,
            detail_only=args.detail_only,
            list_only=args.list_only,
        )
    except (FileNotFoundError, RuntimeError, ValueError) as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1
    if args.list_only:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    print(
        f"已下载 {result['downloadedCount']}/{result['total']} 张票务图片到 "
        f"{result['outputDir']}（失败 {result.get('failedCount', 0)} 张）"
    )
    print(f"清单：{result['manifest']}")
    if result.get("failedCount"):
        for item in result.get("failed", []):
            print(f"失败：{item.get('url')}：{item.get('error')}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
