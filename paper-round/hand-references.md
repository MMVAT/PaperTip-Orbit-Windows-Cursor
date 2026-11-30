# 纸白 · 圆角的链接手形参考

「纸白」最值得借鉴的是 **Breeze Light 的掌形和 Windows Aero 的食指**。前者用三处逐级降低的指节交代手势，掌心保留一整块亮色，和套装已有的纸白填充、石墨描边相配。后者把食指单独伸高，即使手掌盖住链接文字，朝向依然明确。这是原寸图的视觉判断，尚无真人点击耗时或误点率数据。[原寸与放大对照](hand-comparison.png)

| 参考 | 取样画布与热点 | 看原寸时值得注意的细节 |
| --- | --- | --- |
| Windows Aero 链接选择 | 本机系统文件的 32 × 32 帧，热点 (6, 0) | 白掌黑边，指缝深入掌部。食指顶到画布上沿，拇指从明显更低的位置向左展开。图形集中在左上方。 本机原件为 `%SystemRoot%\Cursors\aero_link.cur`。 |
| GNOME Adwaita 48.0 `pointer` | 标称 24，画布 24 × 24，热点 (7, 5) | 黑掌白边，几条短白线分开手指。食指顶端只有几像素宽，热点落在指尖左侧的白边上。 [原尺寸 PNG](https://github.com/GNOME/adwaita-icon-theme/blob/68d76f910d4528bca8874ee3fb1a07a0d2d9753b/src/cursors/pngs/24x24/pointer.png) · [带热点的发行文件](https://github.com/GNOME/adwaita-icon-theme/blob/68d76f910d4528bca8874ee3fb1a07a0d2d9753b/Adwaita/cursors/pointer) |
| KDE Breeze Light `pointing_hand` | 标称 24，栅格画布 32 × 32，热点 (16, 4) | 竖直食指下方是短浅的指节折线，拇指与食指之间形成清楚的凹口。手掌外沿向腕部略收。 [手形 SVG](https://github.com/KDE/breeze/blob/9c05e31109891c419511409503ee63ca567ebe27/cursors/Breeze_Light/Breeze_Light/cursors_scalable/pointer/pointer.svg) · [带热点的发行文件](https://github.com/KDE/breeze/blob/9c05e31109891c419511409503ee63ca567ebe27/cursors/Breeze_Light/Breeze_Light/cursors/pointer) |

**手形占多少像素。** 按不透明度至少 50% 的像素测量，纸白现版的可见外接框为 24 × 27，Windows Aero 为 18 × 24，Breeze Light 为 20 × 21，Adwaita 为 18 × 18。这里比较的是图中选定的原始帧。Windows 与纸白使用 32 像素帧，两款 Linux 主题使用各自的标称 24 帧。放大图保留了原像素，红点只用于标注热点。[原寸对照](hand-comparison.png)

**落实到纸白。** 先沿用现有 32 × 32 的热点 (13, 4) 和竖直食指。可把手掌外沿向内收 1–2 像素，略压低右侧三指，在掌缘留三个浅凹口。这样能保留纸白容易找到的亮色掌面，同时少盖一点链接文字。比较前后版本时，让指尖对准正文链接的同一个字，在白底与深灰底各看一次。[现有手形与热点定义](artwork.py)

**如何读热点。** 坐标从画布左上角 (0, 0) 起算。Windows 和两个 Linux 主题的数值都直接读取自对应尺寸的发行文件。Breeze Light 的 `pointing_hand` 指向 `pointer`，其矢量源记录 (16.5, 4)，表内列出打包栅格的整数值。Windows 将热点所在像素作为鼠标事件的位置，因此参考不同主题时，应先把图中的指尖对齐，再观察手掌覆盖了多少文字。 [Microsoft 对热点的定义](https://learn.microsoft.com/en-us/windows/win32/menurc/about-cursors#the-hot-spot) · [KDE 别名](https://github.com/KDE/breeze/blob/9c05e31109891c419511409503ee63ca567ebe27/cursors/Breeze_Light/Breeze_Light/cursors_scalable/pointing_hand) · [KDE 热点元数据](https://github.com/KDE/breeze/blob/9c05e31109891c419511409503ee63ca567ebe27/cursors/Breeze_Light/Breeze_Light/cursors_scalable/pointer/metadata.json)
