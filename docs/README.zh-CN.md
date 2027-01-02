# Google Flow Skill

[English](../README.md) · [한국어](README.ko.md) · 简体中文

**已经订阅 Google AI Pro 或 Ultra？用套餐内的 Flow 点数生成视频，无需另付视频生成 API 费用。**

通过 Codex 内置浏览器登录 [Google Flow 网页版](https://flow.google.com/)，即可规划镜头、核对点数、下载成片并继续剪辑。此流程无需 Google API 密钥。

| 生成方式 | 准备工作 | 计费方式 |
| --- | --- | --- |
| 用本技能操作 Flow 网页版 | 登录有权使用所选功能的 Google 账号 | 按页面显示的点数消耗，可使用套餐内的余额 |
| 调用 Google Cloud Veo 等按量计费的视频 API | 开发者项目、凭据和结算设置 | 按 API 用量另行计费 |

订阅费仍需支付。额外购买点数、单独调用 API 或使用智能体可能产生费用。其他套餐也可能提供点数。请在生成前核对模型、时长、分辨率和输出数量对应的实际报价。[Flow 点数说明](https://support.google.com/flow/answer/16526234?hl=zh-Hans) · [Google Cloud 视频定价](https://cloud.google.com/model-garden/pricing?hl=zh-CN)

## 在 AI Studio 中生成视频，无需付费 API 密钥

> 用 $google-flow 在 AI Studio 中生成一个 3 秒的镜头，查看最近 30 天的用量。如果需要付费密钥，请停止。

新计划使用 `init --mode studio` 可限定只用 Studio。如果允许在明确达到每日上限后使用最多 5 个 Flow 点数，可选择 `init --mode auto --limit 5`。已有 Flow 队列保持原有流程。智能体在提交前核对网页显示的密钥状态。已选择付费密钥或状态不明确时停止。Python 脚本只管理本地记录。已在 macOS Safari 上成功生成一个不使用 API 密钥的片段，其他浏览器仍需验证。

运行 `python3 google-flow/scripts/flow.py usage --days 30 --html` 获取报告路径。本机跨项目日志保存在 `$CODEX_HOME/google-flow/studio-usage.json`，按账号别名和提交时的本地日期汇总。请勿公开日志。达到上限前的成功次数仅供参考。[Studio 操作说明](../google-flow/references/studio.md) · [订阅说明](https://aistudio.google.com/docs/google-ai-plans)

## 试做一个镜头

> 用 $google-flow 规划一个 3 秒的特写镜头，水滴从蕨叶尖掉落。请核对生成一个结果需要多少点数，在上传或生成前停下。

核对报价后，指定允许生成的镜头和点数上限。可以规划参考图、首尾帧和需要编辑的视频片段。中断后先核对现有任务，再继续处理。只重做指定镜头。审核通过的片段可在本地拼接或交回 Capsule Cinema。

## 安装和卸载

下载并解压仓库，在根目录运行命令。需要 Python 3.9 或更高版本。媒体检查和拼接需要支持 H.264 和 AAC 的 FFmpeg 和 FFprobe。将两者所在目录加入 `PATH` 或设置 `GOOGLE_FLOW_FFMPEG_DIR`。

| 平台 | 安装 | 卸载 |
| --- | --- | --- |
| macOS | `Install.command` 或 `sh google-flow-install.sh` | `Uninstall.command` 或 `sh google-flow-uninstall.sh` |
| Windows | `Google Flow install.cmd` | `Google Flow uninstall.cmd` |
| Linux | `sh google-flow-install.sh` | `sh google-flow-uninstall.sh` |

默认安装在 `~/.codex/skills/google-flow`。如已设置 `CODEX_HOME`，将使用该目录。安装后在新的 Codex 对话中调用 `$google-flow`。技能内部说明和部分命令行消息使用韩语，可要求智能体用中文回复。

如果已安装 Capsule Cinema，安装程序会自动在本地 `SKILL.md` 添加一段带标记的说明。仅当用户或项目选择 Google Flow 时才使用此流程，保留原有默认生成方式和服务商注册表。之后安装或更新 Capsule Cinema 时，请重新运行安装程序。

如需独立安装且不改动 Capsule Cinema，请用第一条命令替代常规安装。第二条命令用于查询状态。在 Windows 上将 `python3` 替换为 `py -3 -X utf8`。

```sh
python3 google-flow/scripts/integration.py install --standalone
python3 google-flow/scripts/integration.py status
```

`installed` 表示技能已安装，`active` 表示已与 Capsule Cinema 关联。卸载时会移除托管段落，将技能备份到 `$CODEX_HOME/skill-backups` 并保留项目文件。如段落已被编辑，卸载会停止。已关联的用户切换到独立模式前需先卸载。

## 离线试用

```sh
python3 google-flow/scripts/flow.py -w Flow-demo draft examples/greenhouse.json
python3 google-flow/scripts/flow.py -w Flow-demo init --limit 0
python3 google-flow/scripts/flow.py -w Flow-demo status
```

首次运行后，图片任务 `leaf` 就绪，视频任务 `drop` 等待图片审核。无需登录、上传或消耗点数。再次查看时只运行最后一条命令。预算仅约束当前队列，不能限制其他标签页或整个账号的用量。

在 macOS 的 Codex 内置浏览器中，曾成功生成、下载并检查一个 3 秒、640×360、24 fps 的片段，消耗了 3 点数。实际费用以当次报价为准。尚未在 Windows 或 Linux 实机上验证在线生成。[测试记录](testing.md)

## 使用须知

在线生成需要可用的 Flow 账号和支持登录及文件传输的内置浏览器。遵守 [Google 条款](https://policies.google.com/terms?hl=zh-CN) 和 [Flow 使用说明](https://support.google.com/flow/answer/16353333?hl=zh-Hans)。遇到访问限制或安全验证时请停止。自行登录，仅上传获得授权的素材。工作目录可能包含路径、提示词、项目标识和点数记录，请勿公开。

本项目为独立开发的非官方工具。[Apache-2.0 许可证](../LICENSE) · [示例](../examples/greenhouse.json)
