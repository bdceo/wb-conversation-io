# wb-conversation-io

WorkBuddy 对话记录导入导出工具。支持 macOS ↔ Windows 双向迁移。

只需告诉脚本任务目录在哪——导出自动生成 `conv.zip`，导入自动读取。

## 使用

### 导出

```bash
python3 scripts/wb_export_task.py --project-path /Users/xxx/aispace/test
```

`conv.zip` 自动生成在任务目录下，和任务文件一起带走。

### 导入

```bash
# 1. 先关掉 WorkBuddy ⚠️

# 2. 预演（不写文件）
python3 scripts/wb_import_task.py --project-path /Users/xxx/aispace/test --dry-run

# 3. 正式导入
python3 scripts/wb_import_task.py --project-path /Users/xxx/aispace/test

# 4. 重新打开 WorkBuddy
```

### 完整迁移流程

```
A 电脑（导出） → 搬运任务文件夹 → B 电脑（导入）
       ↓                              ↓
  conv.zip 自动生成            WorkBuddy 打开任务 → 关掉 → 导入
```

## 安装为 WorkBuddy Skill

```bash
# 克隆或解压到 WorkBuddy skills 目录
git clone https://github.com/bdceo/wb-conversation-io.git ~/.workbuddy/skills/wb-conversation-io
```

之后在 WorkBuddy 中直接说"导出对话"或"导入对话"即可。

## 前提

- Python 3.7+
- 导入前必须关掉 WorkBuddy

## 项目结构

```
wb-conversation-io/
├── SKILL.md                  # WorkBuddy Skill 定义
├── README.md                 # 本文件
├── CHANGELOG.md              # 版本变更记录
├── .gitignore
└── scripts/
    ├── wb_export_task.py     # 导出脚本
    └── wb_import_task.py     # 导入脚本
```

## 许可

MIT
