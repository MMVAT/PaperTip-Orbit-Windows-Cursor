# PaperTip Orbit Windows Cursor

**纸尖 · 星轨** 是一套带 Gork 小球的 Windows 动态鼠标光标。纸白箭头负责指向，凹槽下的小球会眨眼、变换表情，后台运行和忙碌时会出现彩色轨迹。整套覆盖 Windows 的 17 种指针状态，提供浅色和深色两种 Gork 配色。

## 光标状态预览

![纸白箭头在浅色和深色背景上的放大与原寸动态对照，下方展示全部 17 种状态，包括链接手形、三点循环的文本选择、后台运行和彩色忙碌旋涡](docs/images/cursor-states.gif)

图中采用纸白填色、黑色描边，箭头大小为 80%，Gork 大小为 100%，向右、向下各偏移 1 像素。指针轮廓和小球位置由调节器的绘制代码生成。公开预览中的表情和彩色轨迹为单独绘制的动画。

- **正常选择、链接与缩放等状态**沿用 Soft-Pointer 的动作映射。使用完整的 v4.2 参考素材时，普通箭头下的小球每 45.4 秒完成一轮表情变化，四种缩放指针各有对应方向的动作。
- **后台运行与忙碌**各有 112 帧动画。彩色轨迹保留素材原色，边缘不加描边。调整 Gork 描边时，只有小球本体的轮廓会随之变化。
- **文本选择**使用 I 形指针，旁边的三个点每 1.4 秒循环一次，全程保持三点形态。默认关闭描边，可在调节器中开启。

想查看自己桌面上的实际动效，在调节器中应用过自定义方案后，从项目根目录运行下面的命令。它直接读取上次应用的 17 个 Windows 光标文件，按各状态的播放时序截取 11.2 秒，在本机生成同版式的动图 `papertip-gork/dist/installed-cursor-states.gif`。

```powershell
python papertip-gork/preview_installed.py
```

## 打开调节器

适用于 Windows 10 / 11。项目在 Windows 11、Python 3.12 上验证过。

1. [下载完整项目](https://github.com/MMVAT/PaperTip-Orbit-Windows-Cursor/archive/refs/heads/main.zip)并解压。
2. 准备带 Tkinter 的 Python，将 Python 加入 PATH，然后在项目根目录运行：

   ```powershell
   python -m pip install Pillow PyMuPDF
   ```

3. 准备 **Grok Bot Study v4.2 / Soft-Pointer** 动画素材，确认 `Motions` 目录里有 `normal-cycle.ani`、`role-wait.ani` 等文件。调节器和构建脚本优先使用第一行目录中的完整素材，找不到完整素材时读取第二行的原版安装位置。

   ```text
   %LOCALAPPDATA%\Microsoft\Windows\Cursors\PaperTip-Gork\Soft-Pointer\Motions
   %LOCALAPPDATA%\GrokBot-CursorStudy-v2\v4.2\Soft-Pointer\Motions
   ```

4. 双击项目根目录的 [调整 Gork 光标.cmd](<调整 Gork 光标.cmd>)。在浅色和深色背景上查看原寸与两倍放大的动态预览，满意后点 **应用到桌面**。

Windows 鼠标属性中的方案名沿用 **PaperTip-Gork · 自定义**。用过旧版的用户再次打开调节器时，会读回上次应用的设置。要切换方案，按 **Win + R**，输入 `main.cpl`，在「指针」页选择并应用。

## 可以调什么

| 控件 | 调整效果 |
| --- | --- |
| 光标大小、Gork 大小 | 分别缩放到 80%–200%，每格 5%。 |
| 光标描边粗细、Gork 描边粗细 | 分别调整到 0%–200%。100% 为原始粗细，0% 关闭对应描边。 |
| Gork 内缘过渡 | 调整小球描边与填色交界处的宽度。0% 最利落，100% 为原有过渡，200% 最柔和。Gork 描边开启时生效。 |
| 文本选择使用描边 | 默认关闭。勾选后，I 形光标和旁边的三个点分别使用光标、Gork 的描边设置。切换到「文本选择」可预览完整的三点循环。 |
| Gork 左右、Gork 上下 | 在默认位置上各偏移 −8 至 +8 像素。正值向右、向下。「位置归零」移回凹槽下方。 |
| 颜色输入框 | 光标边缘、光标内部、Gork 边缘、Gork 内缘、Gork 内部和眼睛均可单独配色。点色块选色，或粘贴 `#FAFAF5`、`FAFAF5`、`#ABC` 等 HEX 色值。 |

改色时可以先选「白色配色」或「深色配色」，再微调各部位的颜色。要让小球轮廓更显眼，修改「Gork 边缘」的 HEX 值，并把「Gork 描边粗细」设为大于 0%。描边以六倍分辨率绘制后缩小，使弧线更平滑。

如果黑边内侧的浅色过渡太显眼，把「Gork 内缘过渡」从 100% 向左调，在原寸预览里观察。想给这圈过渡指定颜色时，将宽度设为大于 0%，再在「Gork 内缘」输入 HEX 色值。清空色值即可恢复自动配色。旧方案默认采用 100% 宽度和自动配色，保留原来的外观。

要改变桌面上的实际大小，请在调节器里调整「光标大小」，再点「应用到桌面」。调节器会按 Windows 的显示缩放生成匹配的像素档位。例如，80 像素的画布在 150% 显示缩放下使用 120 像素图像。

## 在本机生成安装包

想用默认预设时，可以在项目根目录运行下面的命令。第一条生成石墨色小球，第二条生成纸白色小球。

```powershell
python papertip-gork/compose.py
python papertip-gork/compose.py --white
```

素材放在其他目录时，在构建命令末尾加上 `--source "D:\自己的素材目录\Motions"`。安装包和动态预览会写入 `papertip-gork/dist/`。两款标准预设的每帧都包含 32、48、64、96 和 128 像素五档图像，供 Windows 按显示尺寸选用。

| 预设 | 生成的安装包 | Windows 方案名 |
| --- | --- | --- |
| 深色 Gork | `PaperTip-Gork-Windows.zip` | `PaperTip-Gork` |
| 白色 Gork | `PaperTip-Gork-White-Windows.zip` | `PaperTip-Gork-White` |

完整解压 ZIP，右键 `Install.inf` 选择「安装」，再到 `main.cpl` 的「指针」页选中对应方案。Windows 11 可先点击「显示更多选项」。

## 素材与纸白原版

仓库提供 PaperTip 指针图稿、调节器和状态示意图。Gork 角色与动效素材归 xAI / 相应权利人所有。参考项目注明仅供学习、请勿商用或再分发。构建脚本在本机读取动效素材，生成实际预览和动态安装包。[动效参考及使用说明](https://github.com/blessonism/grok-icon-study)

只想使用纸白箭头，可以直接安装原版，无需准备 Gork 动画素材。[纸白原版安装包](paper-round/dist/Paper-Round-Windows.zip) · [PaperTip 原版项目](https://github.com/MMVAT/PaperTip)
