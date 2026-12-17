# BT 种子搜索 for Solen

将本项目的四个公开搜索源接入 Solen 插件 `search` 操作：APIbay、Nyaa、SolidTorrents 和磁力搜索（CiliSousuo）。结果按 info hash 去重、按做种数和体积排序，并返回可直接使用的磁力链接。站点地址、启用源和请求超时可在插件设置中调整。支持 Solen 传入的 HTTP、HTTPS、SOCKS5 和 SOCKS5H 代理。插件只使用 Python 标准库，不需要额外权限或第三方依赖。

## 当前支持范围

插件包位于 `plugins/bt-seed-search/`，符合 Solen 官方插件仓库的目录约定。当前实现 Solen 协议已经定义的关键词搜索操作，并返回 `items` 列表。根据 Solen 协议文档，桌面端搜索界面和调用入口计划在 0.9.x 提供；更早版本可能尚无入口调用该操作。

插件把种子结果列表放在 `search.items` 中返回。Solen 的协议第 2 版另有 `browse` 交互操作；本适配器暂不提供站点目录浏览，因为本项目现有功能是关键词搜索。MCP skill 尚无公开协议定义，待接口明确后再接入。

## 发布到 Solen

将仓库发布为公开 GitHub 仓库后，可通过 Solen 插件页面添加该仓库。插件仓库的验证与索引发布使用官方可复用工作流；本仓库的 `.github/workflows/verify-solen-plugin.yml` 和 `publish-solen-plugin.yml` 已配置对应入口。

## 本地检查

```bash
python -m py_compile plugins/bt-seed-search/main.py
```

提交前可使用 Solen 主仓库提供的 `plugin-check` 检查插件清单与运行时握手。
