---
name: wb-conversation-io
version: "1.0"
description: "WorkBuddy 对话记录导入导出工具。支持 Mac ↔ Windows 双向迁移。"
trigger_phrases: ["导出对话", "备份对话", "导入对话", "恢复对话", "迁移对话", "对话搬家", "对话记录迁移"]
---

# WorkBuddy 对话导入导出工具

帮助用户在电脑之间迁移 WorkBuddy 的对话记录。只需告诉脚本任务目录在哪。

## 导出

用户说「**导出对话**」或「**备份对话**」时：

1. 确定当前任务目录路径，执行：
   
   ```
   python3 scripts/wb_export_task.py --project-path <任务目录路径>
   ```

2. `conv.zip` 自动生成在任务目录下，告诉用户把整个任务文件夹拷到目标电脑。

## 导入

用户说「**导入对话**」或「**恢复对话**」时：

1. 确定当前任务目录路径。

2. **提示用户先关掉 WorkBuddy**（数据库会被锁定）。

3. 预演：
   
   ```
   python3 scripts/wb_import_task.py --project-path <任务目录路径> --dry-run
   ```

4. 用户确认后正式导入：
   
   ```
   python3 scripts/wb_import_task.py --project-path <任务目录路径>
   ```

5. 提示用户重新打开 WorkBuddy 检查。

## 迁移

用户说「**迁移对话**」或「**对话搬家**」时：

1. 导出端：`python3 scripts/wb_export_task.py --project-path <路径>`
2. 搬运：把整个任务文件夹拷到目标电脑
3. 导入端：目标电脑上用 WorkBuddy 打开该任务 → 开一个空任务 → 关掉 WorkBuddy → `python3 scripts/wb_import_task.py --project-path <路径>`

## 安装

将本仓库克隆或解压后放入 WorkBuddy 的 skills 目录：

```
~/.workbuddy/skills/wb-conversation-io/
```
