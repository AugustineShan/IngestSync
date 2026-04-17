# IngestSync

Obsidian Wiki Ingest 增量管理工具。配合 [claude-obsidian](https://github.com/ericpreisler/claude-obsidian) 使用，扫描 vault 中未 ingest 的 `.md` 文件，生成可粘贴到 Claude Code 的指令。

## 它做什么

claude-obsidian ingest 笔记后会将原始文件归档到 `.raw/` 目录。IngestSync 对比源目录和 `.raw/`，找出还没处理过的文件。

**三个功能：**
1. **扫描增量** — 找出 `.raw/` 中不存在的 `.md` 文件，按来源分组展示
2. **生成指令** — 生成 `ingest <path>` 文本，一键复制到 Claude Code
3. **整理 .raw/** — 修正 `.raw/` 目录结构，使其镜像源目录

**它不执行 ingest，只生成指令。**

## 快速开始

```bash
# 安装依赖
pip install -r requirements.txt

# 配置
cp config.example.json config.json
# 编辑 config.json，填入你的 vault 路径

# 启动
uvicorn main:app --reload --port 8765
# 打开 http://localhost:8765
```

或使用启动脚本：
- **Windows**：双击 `start.bat`
- **Linux/Mac**：`chmod +x start.sh && ./start.sh`

## 配置

首次打开会进入配置页，填写两项：

**Vault 根目录** — 你的 Obsidian vault 的完整路径。

**同步目录** — 需要扫描的 vault 子文件夹名（白名单机制）。只有列出的子文件夹会被扫描，不在白名单中的子文件夹和 vault 根目录下的 `.md` 文件都不会被处理。这样可以避免全库扫描浪费 token。

例如填写 `Chats`，则扫描 `vault/Chats/` 下所有 `.md`，归档对应 `.raw/chats/`。源目录名自动映射为小写的 `.raw/` 子目录。

也可直接编辑 `config.json`（或设置 `VAULT_ROOT` 环境变量）：

```json
{
  "vault_root": "/path/to/your/obsidian/vault",
  "source_map": {
    "Chats": "chats",
    "Diary": "diary"
  },
  "prompt_suffix": ""
}
```

| 字段 | 说明 |
|------|------|
| `vault_root` | Obsidian vault 根目录绝对路径 |
| `source_map` | 源目录 → `.raw/` 子目录映射（键为源目录名，值为小写归档名） |
| `prompt_suffix` | 可选，生成指令末尾附加的文本 |

## 使用流程

1. **配置页**：填入 vault 路径，添加需要同步的子文件夹名，保存
2. **扫描页**：点击「扫描增量」，查看待 ingest 文件列表
3. 勾选需要的文件，点击「生成指令」
4. 一键复制，粘贴到 Claude Code 执行
5. 点击「整理 .raw/」可修正归档目录结构

## 映射规则

```
vault_root/
├── Chats/          → .raw/chats/
├── Diary/          → .raw/diary/
└── .raw/           ← claude-obsidian 归档目录
```

- 源目录名转小写作为 `.raw/` 子目录名
- 子路径完全保留
- 大小写不敏感匹配

## 技术栈

- 后端：Python + FastAPI + Uvicorn
- 前端：Vue 3 CDN + 原生 CSS（单文件，无构建工具）
- 无数据库，文件系统即真相

## 许可

[MIT](LICENSE)
