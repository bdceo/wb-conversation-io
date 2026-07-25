#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
WorkBuddy 对话导入脚本
======================
把 wb_export_task.py 导出的 zip 还原到 WorkBuddy 中。

使用方法
--------
  只需一个参数——任务目录路径, 脚本自动找目录下的 conv.zip:

    python3 wb_import_task.py --project-path /Users/xxx/aispace/test

  也可手动指定 zip 位置:

    python3 wb_import_task.py --archive /somewhere/conv.zip --project-path /Users/xxx/aispace/test

  导入流程:
    1) 先关掉 WorkBuddy ⚠️
    2) 预演: 加上 --dry-run 先看一眼
    3) 正式导入: 去掉 --dry-run
    4) 重开 WorkBuddy 检查

支持 macOS / Windows / Linux, 4 个方向互导。
"""
import argparse
import os
import sys
import json
import sqlite3
import zipfile

WB = os.path.expanduser("~/.workbuddy")
PROJECTS_DIR = os.path.join(WB, "projects")
DB = os.path.join(WB, "workbuddy.db")


def encode(path):
    p = path
    while p and p[0] in ("/", "\\"):
        p = p[1:]
    return p.replace("/", "-").replace("\\", "-")


def norm(p):
    return p.replace("\\", "/").lower()


def list_projects():
    print("当前 ~/.workbuddy/projects 下的目录:")
    if not os.path.isdir(PROJECTS_DIR):
        print("  (目录不存在)")
        return
    for d in sorted(os.listdir(PROJECTS_DIR)):
        full = os.path.join(PROJECTS_DIR, d)
        if os.path.isdir(full):
            n = len([f for f in os.listdir(full) if f.endswith(".jsonl")])
            print(f"  {d}   (对话数: {n})")


def resolve_target(project_path, encoded_dir_arg):
    if encoded_dir_arg:
        return os.path.join(PROJECTS_DIR, encoded_dir_arg)
    base = encode(project_path)
    for cand in (base, base.replace(":", "-"), base.replace(":", "")):
        c = os.path.join(PROJECTS_DIR, cand)
        if os.path.isdir(c):
            return c
    return None


def main():
    ap = argparse.ArgumentParser(description="WorkBuddy 单项目对话导入: 把导出的 zip 还原到 WorkBuddy 中")
    ap.add_argument("--archive", help="导出对话的 zip 文件路径, 默认自动在任务目录下查找: <project-path>/conv.zip")
    ap.add_argument("--project-path", help="任务目录完整路径 (Mac: /Users/xxx/aispace/test, Win: C:\\Users\\xxx\\aispace\\test). 未指定 --archive 时必需。")
    ap.add_argument("--encoded-dir", help="自动定位失败时, 手动指定 projects 下的编码目录名")
    ap.add_argument("--old-home", default=None, help="旧电脑的 home 目录, 默认读 manifest")
    ap.add_argument("--new-home", default=None, help="本机 home 目录, 默认自动推导")
    ap.add_argument("--dry-run", action="store_true", help="预演模式: 只预览, 不写文件")
    ap.add_argument("--list-projects", action="store_true", help="列出本机 projects 目录")
    args = ap.parse_args()

    if args.list_projects:
        list_projects()
        return

    # 确定 archive 路径: 显式指定 > 从任务目录推导
    archive = None
    if args.archive:
        archive = args.archive
    elif args.project_path:
        archive = os.path.join(args.project_path, "conv.zip")
    if not archive and not args.encoded_dir:
        print("[错误] 需要 --project-path 或 --archive 或 --encoded-dir")
        sys.exit(1)

    # 如果只有 --encoded-dir 没有 --project-path 和 --archive, 无法导入
    if not args.project_path and not archive and not args.encoded_dir:
        print("[错误] 需要 --project-path 参数（指定任务目录的完整路径）")
        sys.exit(1)

    if not os.path.isfile(archive):
        print(f"[错误] 对话压缩包不存在: {archive}")
        if not args.archive:
            print("        未指定 --archive, 自动查找 <project-path>/conv.zip 失败。")
            print("        请确认导出后的 conv.zip 在任务目录下, 或用 --archive 手动指定。")
        sys.exit(1)

    with zipfile.ZipFile(archive) as zf:
        manifest = json.loads(zf.read("manifest.json"))
        conv_names = [n for n in zf.namelist()
                      if n.startswith("conversations/") and n.endswith(".jsonl")]
        extra_names = [n for n in zf.namelist() if n.startswith("extras/")]
        conv_data = {os.path.basename(n): zf.read(n).decode("utf-8", "replace") for n in conv_names}
        extra_data = {os.path.basename(n): zf.read(n) for n in extra_names}

    old_home = args.old_home or manifest.get("old_home") or ""
    old_root = manifest.get("old_projects_root") or os.path.dirname(manifest.get("old_project_path", ""))
    if args.new_home:
        new_home = args.new_home.replace("\\", "/")
    else:
        new_home = os.path.expanduser("~").replace("\\", "/")
    new_root = os.path.dirname(args.project_path.replace("\\", "/")) if args.project_path else os.path.dirname(new_home)

    target = resolve_target(args.project_path or "", args.encoded_dir)
    if target is None:
        print("[错误] 无法自动定位目标目录。请先用 WorkBuddy 打开该项目(生成编码目录), 然后:")
        print("  python wb_import_task.py --list-projects")
        print("  python wb_import_task.py --archive X.zip --encoded-dir <上面的目录名>")
        list_projects()
        sys.exit(1)

    # 让 cwd 与 workspaces 表里的路径字符串完全一致
    new_cwd = args.project_path
    if os.path.exists(DB):
        try:
            con = sqlite3.connect(DB)
            cur = con.cursor()
            cur.execute("SELECT path FROM workspaces")
            ws = [r[0] for r in cur.fetchall()]
            con.close()
            tn = norm(args.project_path or "")
            for p in ws:
                if norm(p) == tn:
                    new_cwd = p
                    break
        except Exception as e:
            print(f"[警告] 读取 workspaces 失败: {e}")

    print(f"[目标目录] {target}")
    print(f"[会话 cwd] {new_cwd}")
    print(f"[路径替换] {old_home} -> {new_home}")
    if old_root and new_root:
        print(f"            {old_root} -> {new_root}")

    def do_replace(s):
        """替换 JSONL 文本中的旧路径为新路径。

        JSON 文件中反斜杠会被转义为 \\\\ (双反斜杠字符)。
        所以搜索时必须同时尝试原始形式和转义形式:
          - Mac 路径 /Users/xxx -> JSON 文本中也是 /Users/xxx (无转义)
          - Win 路径 C:\\Users\\xxx -> JSON 文本中是 C:\\\\Users\\\\xxx (转义后双倍)
        """
        total = 0
        pairs = []
        for old_val, new_val in [(old_root, new_root), (old_home, new_home)]:
            if not old_val or not new_val or old_val == new_val:
                continue
            # 原始形式 (匹配正斜杠路径)
            pairs.append((old_val, new_val))
            # JSON 转义形式 (匹配反斜杠路径: C:\\Users -> JSON文本中的 C:\\\\Users)
            old_escaped = old_val.replace("\\", "\\\\")
            if old_escaped != old_val:
                new_escaped = new_val.replace("\\", "\\\\")
                pairs.append((old_escaped, new_escaped))
        # 长路径优先 (old_root 比 old_home 长, 先替换避免部分匹配)
        pairs.sort(key=lambda x: len(x[0]), reverse=True)
        for old_val, new_val in pairs:
            c = s.count(old_val)
            s = s.replace(old_val, new_val)
            total += c
        # 目标是 Mac/Linux (正斜杠) 时, 把路径后缀中残留的双反斜杠转为正斜杠
        # 注意: 只替换双反斜杠(字面\), 不动单反斜杠(JSON转义序列如 \n \t)
        if new_root and "\\" not in new_root:
            c = s.count("\\\\")
            if c:
                s = s.replace("\\\\", "/")
                total += c
        return s, total

    if args.dry_run:
        print(f"[DRY-RUN] 将导入 {len(conv_data)} 个对话到: {target}")
        for fn in conv_data:
            print(f"  - {fn}")
        print("[DRY-RUN] 未写入任何文件。去掉 --dry-run 正式执行。")
        return

    os.makedirs(target, exist_ok=True)
    total_repl = 0
    for fn, data in conv_data.items():
        data, c = do_replace(data)
        total_repl += c
        with open(os.path.join(target, fn), "w", encoding="utf-8") as f:
            f.write(data)
    for fn, data in extra_data.items():
        with open(os.path.join(target, fn), "wb") as f:
            f.write(data)

    inserted = 0
    if os.path.exists(DB) and manifest.get("sessions"):
        import time
        con = sqlite3.connect(DB)
        con.row_factory = sqlite3.Row
        cur = con.cursor()
        cur.execute("PRAGMA table_info(sessions)")
        cols = [r[1] for r in cur.fetchall()]
        cur.execute("SELECT path FROM workspaces")
        ws = [r[0] for r in cur.fetchall()]
        tn = norm(new_cwd)
        if not any(norm(p) == tn for p in ws):
            cur.execute("INSERT OR IGNORE INTO workspaces (path, last_opened_at) VALUES (?, ?)",
                        (new_cwd, int(time.time() * 1000)))
        for s in manifest["sessions"]:
            s = dict(s)
            s["cwd"] = new_cwd
            valid = {k: s[k] for k in s if k in cols}
            ph = ",".join("?" * len(valid))
            cur.execute(f"INSERT OR REPLACE INTO sessions ({','.join(valid.keys())}) VALUES ({ph})",
                        list(valid.values()))
            inserted += 1
        con.commit()
        con.close()

    print(f"[完成] 导入 {len(conv_data)} 个对话文件 | 数据库会话 {inserted} 条 | 路径替换 {total_repl} 处")
    print(f"        位置: {target}")


if __name__ == "__main__":
    main()
