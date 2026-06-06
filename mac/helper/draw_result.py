import os
import re
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
from matplotlib.colors import to_rgba

# HSL to RGB 转换函数（0-1 范围）
def hsl_to_rgb(h, s, l):
    """Convert HSL to RGB.

    Args:
        h (float): Hue in [0, 1].
        s (float): Saturation in [0, 1].
        l (float): Lightness in [0, 1].

    Returns:
        tuple[float, float, float]: RGB components in [0, 1].
    """
    def hue_to_rgb(p, q, t):
        if t < 0: t += 1
        if t > 1: t -= 1
        if t < 1/6: return p + (q - p) * 6 * t
        if t < 1/2: return q
        if t < 2/3: return p + (q - p) * (2/3 - t) * 6
        return p

    if s == 0:
        r = g = b = l
    else:
        q = l + s - l*s if l < 0.5 else l + s*(1-l)
        p = 2*l - q
        r = hue_to_rgb(p, q, h + 1/3)
        g = hue_to_rgb(p, q, h)
        b = hue_to_rgb(p, q, h - 1/3)
    return r, g, b

def parse_data(tsv_data):
    """
    Optimal Unicast(64QAM CSMA BINDING)|improve gianst co-broad|opt-multi-ap(QPSK COFLOOD BINDING)|improve gianst co-broad|
    Uncooperative Broadcast(QPSK CSMA NONBINDING)|improve gianst co-broad|Cooperative Broadcast(QPSK coflood NONBINDING)
    """
    lines = tsv_data.strip().split('\n')
    data = []
    for line in lines:
        row = list(map(float, line.strip().split('\t')))
        data.append(row)
    data = np.array(data).T 

    # 提取 throughput 和 improve（交替列）
    throughputs = [
        data[0],  # Optimal Unicast
        data[2],  # opt-multi-ap
        data[4],  # Uncoop Broadcast
        data[6]   # Cooperative Broadcast
    ]

    improve_ratios = [
        data[1],  # improve for Optimal Unicast
        data[3],  # improve for opt-multi-ap
        data[5]   # improve for Uncoop Broadcast
    ]

    return np.array(throughputs), np.array(improve_ratios)

data = """
613.12	123.1976775	44697.68	1.689907843	59130.74	1.277422877	75534.96
1510.84	44.10934315	38234.28	1.74299503	58221.12	1.144638921	66642.16
2663.66	24.24868039	37900.8	1.704191996	53635.46	1.204245102	64590.24
4154.42	14.95369269	36761.94	1.689897758	51581.56	1.204382341	62123.92
5895.24	10.44866706	36247.6	1.699351129	50200.74	1.227021753	61597.4
"""

title = """
Random M-AP, MAC, #users=500		
""".replace("	", "").replace("\n", "") # this string will be implicitly used for choosing the label of left y axis

user_match = re.search(r'users=(\d+)', title)
has_500_user = user_match and int(user_match.group(1)) == 500

throughputs, improve_ratios = parse_data(data)
throughputs /= 2400

# 设计高明度（l=0.75）、中等饱和（s=0.6）的冷色系 HSL
base_hues = [0.65, 0.52, 0.05, 0.33]  # 蓝、青、绿、黄绿（冷→暖边界，保持高明度）
s = 0.6
l = 0.70

# 生成 RGB 颜色
colors_rgb = [hsl_to_rgb(h, s, l) for h in base_hues]

# 折线颜色：稍深一点但保持区分（用于 marker 和 line）
line_colors_rgb = [hsl_to_rgb(h, s+0.1, 0.55) for h in base_hues[:3]]  # 前三种方法

# 设置样式
sns.set_style("whitegrid")
plt.rcParams['hatch.linewidth'] = 0.8

# 数据（保持不变）
ap_nums = [4, 9, 16, 25, 36]
methods = [
    'Optimal Unicast',
    'Optimal MAPC',
    'UnCo. Broadcast',
    'Co. Broadcast'
]

# 创建图形
fig, ax1 = plt.subplots(figsize=(9, 5))

# 柱状图位置
bar_width = 0.18
index = np.arange(len(ap_nums))

# 柱子 pattern（保证打印可读）
hatches = ['...', '///', 'xxx', '+++']  # 四种填充，包括 Cooperative Broadcast

# 绘制柱子（保持不变）
for i, method in enumerate(methods):
    ax1.bar(index + i * bar_width, throughputs[i], bar_width,
            label=method, color=colors_rgb[i], edgecolor='black', linewidth=0.8,
            hatch=hatches[i], alpha=0.8)

# 左 y 轴
ax1.set_xlabel('AP Number', fontsize=14)
ax1.set_ylabel('Throughput\n(#packets / slot)' if ("MAC+PHY" in title) else "Throughput\n(#non-collided transmissions / slot)", fontsize=13)

# ✅ 计算每组柱子的中心位置（用于折线对齐）
n_bars = len(methods)
bar_center_offset = bar_width * (n_bars - 1) / 2
bar_centers = index + bar_center_offset

# 设置 x 轴刻度在柱子组中心
ax1.set_xticks(bar_centers)
if has_500_user:
    ax1.set_ylim(0, 35)
else:
    ax1.set_ylim(0, 7.5)
ax1.set_xticklabels(ap_nums, fontsize=12)
ax1.tick_params(axis='y', labelsize=12)

# 右 y 轴
ax2 = ax1.twinx()
ax2.grid(False)
ax2.set_yscale('log')
if has_500_user:
    ax2.set_ylim(0.5, 150)
else:
    ax2.set_ylim(0.5, 30)
ax2.axhline(y=1, color='gray', linestyle='--', linewidth=1.5, alpha=0.7, zorder=0)

# 折线 marker 形状不同（保证黑白可读）
markers = ['o', 's', '^']  # 圆圈、方块、三角
ratio_labels = methods[:3]
for i in range(3):
    # ✅ 折线 x 坐标对齐到柱子组中心
    ax2.plot(bar_centers, improve_ratios[i], marker=markers[i], markersize=6,
             linestyle='-', color=line_colors_rgb[i], label=f'{ratio_labels[i]}',
             linewidth=2, markeredgewidth=1, markeredgecolor='black')

ax2.set_ylabel('Throughput Ratio', fontsize=13)
ax2.tick_params(axis='y', labelsize=12)

# 标题
plt.title(title, fontsize=16, fontweight='bold', pad=15)

# 合并图例
lines1, labels1 = ax1.get_legend_handles_labels()
lines2, labels2 = ax2.get_legend_handles_labels()
legend = ax1.legend(lines1 + lines2, labels1 + labels2,
                    loc='upper center',
                    bbox_to_anchor=(0.5, -0.15),
                    ncol=4,
                    fontsize=11,
                    frameon=True,
                    fancybox=False,
                    edgecolor='black')

# 让 pattern 显示出来
for i, patch in enumerate(legend.get_patches()[:4]):
    patch.set_hatch(hatches[i])
    patch.set_edgecolor('black')

# 布局
fig.tight_layout()
plt.subplots_adjust(bottom=0.25, top=0.9)

# 显示
os.makedirs('figs', exist_ok=True)
fig.savefig(f'figs/{title.replace("#", "").replace("=", "_")}.png', format='png', bbox_inches='tight', dpi=300)
fig.savefig(f'figs/{title.replace("#", "").replace("=", "_")}.pdf', format='pdf', bbox_inches='tight', dpi=300)
plt.show()