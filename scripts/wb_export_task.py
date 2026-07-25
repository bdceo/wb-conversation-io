#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
WorkBuddy 对话导出脚本
======================
把 WorkBuddy 项目的对话记录导出成 zip 包, 放在项目目录下。

使用方法
--------
  只需一个参数——任务目录路径:

    python3 wb_export_task.py --project-path /Users/xxx/aispace/test

  导出的 conv.zip 自动生成在任务目录下, 和项目文件一起带走即可。

  其他功能:
    --list-projects      列出本机所有可导出的项目
    --output <路径>      指定导出位置(默认: <project-path>/conv.zip)
    --source-dir <名称>  Windows 编码目录定位失败时手动指定

支持 macOS / Windows / Linux
"""

import argparse
import datetime
import json
import os
import platform
import sqlite3
import sys
import zipfile

WB = os.path.expanduser("~/.workbuddy")
PROJECTS_DIR = os.path.join(WB, "projects")
DB = os.path.join(WB, "workbuddy.db")


# ── 工具函数 ──────────────────────────────────────


def encode(path):
    """把项目绝对路径编码成 WorkBuddy 内部目录名。"""
    p = path
    while p and p[0] in ("/", "\\"):
        p = p[1:]
    return p.replace("/", "-").replace("\\", "-")


def resolve_source(project_path, source_dir_arg):
    """定位源编码目录 (自动推测或手动指定)，跨平台兼容。"""
    if source_dir_arg:
        return os.path.join(PROJECTS_DIR, source_dir_arg)
    base = encode(project_path)
    # Windows 上编码名可能含冒号, 尝试多种变体
    for cand in (base, base.replace(":", "-"), base.replace(":", "")):
        c = os.path.join(PROJECTS_DIR, cand)
        if os.path.isdir(c):
            return c
    return None


def list_projects():
    """列出 ~/.workbuddy/projects/ 下所有有对话的项目。"""
    if not os.path.isdir(PROJECTS_DIR):
        print("  (projects 目录不存在)")
        return

    print("可导出的项目 (下划线 = 编码后的目录名):")
    print(f"  提示: /Users/xxx/my-project → Users-xxx-my-project")
    print(f"        C:\\Users\\xxx\\my-project  → C--Users-xxx-my-project (等变体)")
    print()

    try:
        con = sqlite3.connect(DB)
        cur = con.cursor()
        # 建立 cwd → title 映射 (显示项目名)
        cur.execute("SELECT cwd, title, created_at FROM sessions ORDER BY created_at DESC")
        sessions_by_cwd = {}
        for cwd, title, ts in cur.fetchall():
            if cwd not in sessions_by_cwd:
                sessions_by_cwd[cwd] = []
            sessions_by_cwd[cwd].append((title or "(无标题)", ts))
        con.close()
    except Exception:
        sessions_by_cwd = {}

    dirs = sorted(os.listdir(PROJECTS_DIR))
    for d in dirs:
        full = os.path.join(PROJECTS_DIR, d)
        if not os.path.isdir(full):
            continue
        jsonls = [f for f in os.listdir(full) if f.endswith(".jsonl")]
        if not jsonls:
            continue
        # 尝试从 db 中匹配项目路径
        # (编码名反解不精确, 所以只显示项目目录名更友好)
        print(f"  📁 {d}")
        print(f"     对话文件: {len(jsonls)} 个")
        # 看是否有匹配的 cwd
        for cwd, sessions in sessions_by_cwd.items():
            if encode(cwd) == d:
                print(f"     项目路径: {cwd}")
                for title, ts in sessions[:3]:
                    dt = datetime.datetime.fromtimestamp(ts / 1000).strftime("%m-%d %H:%M") if ts else ""
                    print(f"       - {title}  ({dt})")
                if len(sessions) > 3:
                    print(f"       ... 还有 {len(sessions)-3} 条")
                break
        print()


# ── 主流程 ──────────────────────────────────────


def main():
    ap = argparse.ArgumentParser(
        description="WorkBuddy 对话导出: 把项目的对话记录打包成 zip",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    ap.add_argument("--project-path", required=True, help="任务目录完整路径 (Mac: /Users/xxx/aispace/test, Win: C:\\Users\\xxx\\aispace\\test)")
    ap.add_argument("--output", help="导出 zip 路径, 默认输出在任务目录下: <project-path>/conv.zip")
    ap.add_argument("--source-dir", help="(兜底) 手动指定 projects 下的编码目录名, Windows 上自动定位失败时使用")
    ap.add_argument("--list-projects", action="store_true", help="列出可导出的项目")
    args = ap.parse_args()

    if args.list_projects:
        list_projects()
        return

    if not args.project_path:
        ap.print_help()
        print()
        print("请提供 --project-path 参数（任务目录的完整路径）。")
        sys.exit(1)

    proj = os.path.abspath(args.project_path)
    if not os.path.isdir(proj):
        print(f"[错误] 任务目录不存在: {proj}")
        sys.exit(1)

    # 默认输出到任务目录下
    output = args.output if args.output else os.path.join(proj, "conv.zip")

    src = resolve_source(proj, args.source_dir)
    if src is None:
        print(f"[错误] 未找到该项目的对话数据目录。")
        print(f"       项目: {proj}")
        print(f"       尝试用 --source-dir 手动指定: python wb_export_task.py --list-projects")
        list_projects()
        sys.exit(1)
    encoded = os.path.basename(src)

    # 收集 jsonl 对话文件
    jsonls = sorted(f for f in os.listdir(src) if f.endswith(".jsonl"))
    extras = sorted(
        f for f in os.listdir(src)
        if not f.endswith(".jsonl") and os.path.isfile(os.path.join(src, f))
    )

    # 从数据库读取会话元数据
    sessions_meta = []
    if os.path.exists(DB):
        try:
            con = sqlite3.connect(DB)
            con.row_factory = sqlite3.Row
            cur = con.cursor()
            cur.execute("SELECT * FROM sessions WHERE cwd = ?", (proj,))
            sessions_meta = [dict(r) for r in cur.fetchall()]
            con.close()
        except Exception as e:
            print(f"[警告] 读取数据库失败, 将仅导出对话文件: {e}")

    # manifest 元信息
    manifest = {
        "tool": "wb_export_task",
        "version": "1.1",
        "source_os": platform.system().lower(),
        "exported_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "old_project_path": proj,
        "old_encoded": encoded,
        "old_home": os.path.expanduser("~"),
        "old_projects_root": os.path.dirname(proj),
        "session_count": len(jsonls),
        "sessions": sessions_meta,
        "conversation_files": jsonls,
    }

    # 打包
    output = os.path.abspath(output)
    out_dir = os.path.dirname(output)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        for f in jsonls:
            zf.write(os.path.join(src, f), os.path.join("conversations", f))
        for f in extras:
            zf.write(os.path.join(src, f), os.path.join("extras", f))

    size = os.path.getsize(output)
    print(f"[完成] 项目: {proj}")
    print(f"        编码目录: {encoded}")
    print(f"        对话文件: {len(jsonls)} 个 | 会话元数据: {len(sessions_meta)} 条")
    if sessions_meta:
        for s in sessions_meta:
            t = s.get("title", "") or "(无标题)"
            st = s.get("status", "")
            print(f"          - {t[:50]}  [{st}]")
    print(f"        输出: {output}  ({size/1024:.1f} KB)")


if __name__ == "__main__":
    main()
