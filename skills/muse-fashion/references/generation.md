# 生成与账号说明

## 手动生成

选定商品母图，复制教程中的一段完整提示词，替换服装、动作和时间。确认上传范围和可能消耗的额度，再在自己的 Muse 会话里发送。保留原始下载文件用于验收。在线生成无法保证每次复现完全相同的脸、纹理和动作。

## 已有叠号 MCP 的环境

[叠号项目](https://github.com/ldjx7/multi-agent-account-manager) 是可选依赖。服务端版本与客户端配置会影响可用工具。只使用当前会话实际提供的接口，不在仓库、日志或聊天里存放令牌、Cookie 和验证码。

1. 用 `diehao_list_accounts` 按 `provider_id=muse` 筛选，检查登录状态和视频能力。周额度百分比不能换算成剩余视频条数。
2. 确认账号或用户允许的选择范围、方案与提交次数。多版先列出每版的差异。用户只要求一条时不批量提交。
3. 在授权范围内调用 `diehao_start_task`，指定 `account_uuid`、`prompt` 和 `attachment_paths`。复核返回账号，私下保存任务编号。默认只给商品图和提示词。对标片仅用于本地分析，用户有权且明确要求时才能另行上传。
4. 用 `diehao_get_task` 查询原任务。等待批准时提示用户操作。遇到 429、502、登录失效、额度不足或无明确结果时，记录状态并停止重复提交，检查原任务和已有文件。没有额外授权不换号或重试。
5. 有可播放文件后再抽帧。任务已提交、返回文字和已验收视频分开报告。

## Windows 本地面板

这条路径使用本地独立的 Chrome 资料夹，与叠号中的账号没有自动关联。命令在仓库根目录执行。面板需要带 Tk 的 Python 和 Pillow。建稿可以离线完成。

```powershell
$m = 'skills/muse-fashion/scripts/muse.py'
py -3.11 -X utf8 $m add 演示店
py -3.11 -X utf8 $m draft 演示店 镜拍 examples/look.jpg examples/mirror.txt
py -3.11 -X utf8 $m list
py -3.11 -X utf8 $m panel
```

同一别名只需创建一次。`show 编号` 查看草稿。仅在用户指定时使用 `assign 编号 新别名` 改派草稿。图片支持 PNG、JPEG 和 WebP。草稿保存路径与文件摘要，之后请不要移动或覆盖图片。

可选的在线操作依赖 Windows、默认 Program Files 下的 Google Chrome 和 `py -3.11 -m pip install playwright`。运行 `open 演示店` 后由用户本人完成登录。核实状态后使用 `update 演示店 可用 "已人工核实"`，并关闭对应登录窗口。仅在已授权时运行 `submit 编号 演示店`。用户在弹窗核对网页上的实际账号、图片和提示词，确认一次上传。网页控件有变化时手动核对，切勿连续点击发送。

`view 编号` 可打开会话。验证后使用 `mark 编号 已完成` 或 `mark 编号 未生成`。卡在准备中时，先确认浏览器不再发送，再标为待核对。近七天发送数只统计本机记录。

本地状态在 `%LOCALAPPDATA%\MuseFashion`。资料夹可能包含浏览器登录状态、图片路径和任务记录，请勿打包分享。
