# PaperTip · 纸尖

一套可以自己调大小和颜色的 Windows 光标。主箭头采用纸白填充、石墨灰描边，左边缘接近竖直，右下方略微内凹。100% 原寸下，主箭头在 32 像素画布上占 **16 × 21 像素**。整套包含 17 种指针状态，只有忙碌圆环会动，1.6 秒转一圈。

![纸尖光标在浅色、深色和蓝色背景上的效果，以及全部 17 种指针状态](paper-round/dist/Paper-Round-overview.png)

## 安装光标

适用于 Windows 10 和 Windows 11。直接使用成品只需下载光标包。

1. [下载 Windows 光标包](https://raw.githubusercontent.com/MMVAT/PaperTip/main/paper-round/dist/Paper-Round-Windows.zip)，解压整个 ZIP，把 `Install.inf` 和 `Cursors` 文件夹放在同一目录。
2. 右键 `Install.inf`，选择 **安装**。Windows 11 的右键菜单中，可以先点 **显示更多选项**。
3. 按 **Win + R**，输入 `main.cpl` 并回车。在 **指针** 选项卡的 **方案** 下拉框中选择 **纸白 · 圆角**，点 **应用**。

要换回之前的光标，在同一处选择原方案即可。

## 调整大小和配色

项目自带一个 Windows 桌面调节器，可在浅色和深色背景上预览效果。Windows 11 的辅助功能大小滑块在部分配置上会切回系统指针样式。使用项目调节器可以保留纸尖的造型。

1. [下载并解压完整项目](https://github.com/MMVAT/PaperTip/archive/refs/heads/main.zip)，按上一节安装 **纸白 · 圆角**。
2. 安装带有 Tkinter 的 Python，并将 Python 加入 PATH。项目在 Windows 11、Python 3.12 上验证过。在项目目录打开终端，运行下面的命令安装依赖。

   ```powershell
   python -m pip install Pillow PyMuPDF
   ```

3. 双击项目根目录的 **调整纸白光标.cmd**。把 **大小** 调到 **80%–200%** 之间，每格 5%。点 **填色** 和 **描边** 选择颜色。
4. 点 **应用到桌面**。调节器会为当前用户生成完整的 17 个光标，并保存为 **纸白 · 自定义**。点 **恢复纸白原版** 可以切回安装时的方案。

## 预览与构建

在本地用浏览器打开仓库根目录的 [cursor-samples.html](cursor-samples.html)，可以切换 17 种状态，在三种背景上查看放大图和原寸图，并将鼠标移入预览区试用。

矢量轮廓、填色、描边和点击热点都定义在 [artwork.py](paper-round/artwork.py)。修改后，在项目根目录运行下面的构建命令。

```powershell
python paper-round/build.py
```

构建会更新本地预览，并在 [dist 目录](paper-round/dist/) 生成安装 ZIP、解压版安装目录和光标总览图。每个光标都包含 32、40、48、56、64、80、96 和 128 像素八档图像。链接手形的原寸对照和设计参考见[调研记录](paper-round/hand-references.md)。
