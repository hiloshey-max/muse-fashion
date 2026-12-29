# Muse Fashion

用两种方法制作穿搭视频。想保留视频中的人物，就把原视频和服装图一起交给 Muse。想用商品图中的模特，就从参考视频里拆出镜头和动作，配合商品图生成。

[下载技能安装包](https://github.com/hiloshey-max/muse-fashion/releases/latest) · [直接换装教案](skills/muse-fashion/references/direct-outfit.md) · [拆镜与质检教程](skills/muse-fashion/references/tutorial.md)

## 保留原片人物 · 咖啡馆换装

![咖啡馆换装成片的开头、后退、侧身和回正](examples/cafe-preview.jpg)

[观看 8 秒直出视频](examples/cafe.mp4) · [查看整套服装](examples/cafe-outfit.jpg) · [复制实际提示词](skills/muse-fashion/references/cafe-prompt.txt)

试着暂停在第 6 秒。画面右侧举手机，提包的肩靠近镜子，黑白包露在大腿前方。三个位置一起看，很容易判断侧身有没有转反。

附上你有权使用的原视频和穿搭图，试试这个请求。

> 用 $muse-fashion 直接给视频里的人物换装。保留原片的脸、动作、侧身方向、机位和场景，衣服和鞋包用全身图里的款式。只生成一条，返回原生 MP4，不用旧视频合成。

[完整教案](skills/muse-fashion/references/direct-outfit.md) 还介绍了如何在 Muse 只回复文字时取回已有文件。公开示例提供直出结果，拍摄参考原片未公开。安装包内含技能、提示词和教程，视频单独放在仓库中。

## 保留商品图模特 · 两种场景

![灰紫马甲母图、街拍正背面和镜拍细节](examples/overview.jpg)

[全身母图](examples/look.jpg) · [15 秒街拍转身](examples/street.mp4) · [8 秒室内镜拍](examples/mirror.mp4) · [中文实操教程](skills/muse-fashion/references/tutorial.md)

## 先试一次离线拆镜

准备 Python 3.11、FFmpeg 和 ffprobe。确保终端可以运行这两个命令。以下命令在仓库根目录执行，Windows 如果找不到 python，可替换成 `py -3.11`。

```sh
git clone https://github.com/hiloshey-max/muse-fashion.git
cd muse-fashion
python -m pip install -r requirements.txt
python skills/muse-fashion/scripts/shot_review.py examples/mirror.mp4 work/demo
```

打开 `work/demo/review_01.jpg` 看每半秒的画面，再看 `metrics.json` 里的候选切点。这一步在本地运行，不需要 Muse 账号。输出目录必须是新目录，重复试验可用 `work/demo2`。

## 安装为 Codex 技能

将 [skills/muse-fashion](skills/muse-fashion) 整个文件夹复制到个人技能目录。已有同名定制版时先备份或合并。

**Windows PowerShell**

```powershell
$dest = Join-Path $HOME '.codex/skills/muse-fashion'
if (Test-Path $dest) { throw '已有同名技能，请先检查版本' }
New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
Copy-Item -Recurse -LiteralPath ./skills/muse-fashion -Destination $dest
```

**macOS / Linux**

```sh
mkdir -p ~/.codex/skills
test -e ~/.codex/skills/muse-fashion || cp -R skills/muse-fashion ~/.codex/skills/
```

使用自定义 CODEX_HOME 时相应替换目录。新开对话，附上自己的商品图和对标视频，试试这句话。

> 用 $muse-fashion 拆解我上传的短片。保留我图里的马甲、内搭和裤子，复刻动作和构图。先写一条 8 秒镜拍提示词，不提交。

得到视频后，再附上母图、对标片与成片。

> 用 $muse-fashion 同秒比较两条视频。标出扣子、袖口、裤带和包发生变化的时间，给我一版只修改最大偏差的提示词。

## 可选生成方式

可以手动复制提示词，也可以使用已配置的叠号 MCP 或 Windows 本地草稿面板。[生成与账号说明](skills/muse-fashion/references/generation.md) 包含命令、授权范围和失败处理。仓库不附带账号、额度或登录数据。在线生成依赖第三方服务，网页控件可能变化。

## 示例与许可

项目代码和文档使用 [MIT](LICENSE)。`examples/` 中的 AI 生成图像、视频和预览单独提供，供学习、复现教案和测试使用，不随 MIT 授权。商用或独立再分发请先获得授权。视频均为静音。咖啡馆换装保留 Muse 原生文件，另外两条视频为压缩版。请用有权使用的商品图和人物素材替换样例。

方法参考 [Eric 的 X 文章](https://x.com/lievancool/status/2129942885785325971) 及[中文转载](https://inspirationworld.ai/zh-cn/prompts/drama-workshop/tutorials/lievancool-muse-video-recreation)。教程根据实际制作过程重新编写。本项目与 Muse、叠号及 OpenAI 无官方隶属关系。
