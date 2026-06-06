import matplotlib.pyplot as plt
import numpy as np

# HSL to RGB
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

# 配色方案
base_hues = [0.65, 0.52, 0.05, 0.33]  # 蓝、青、绿、黄绿
s = 0.6
l = 0.70
colors_rgb = [hsl_to_rgb(h, s, l) for h in base_hues]

# 标记形状
markers = ['o', 's', 'D', '^']  # 四种形状
linestyles = ['-', '--', '-.', ':']
linewidths = [5.5, 5.5, 5.5, 6.0]

methods = [
    'Optimal Unicast',
    'Optimal MAPC',
    'Uncooperative Broadcast',
    'Cooperative Broadcast'
]

# 数据：user_num 和 spectral efficiency (bits/s/Hz)
user_nums = [50, 100, 200, 300, 400, 500]
efficiencies = np.array([
    [2.01323, 2.47997, 2.65456, 2.69078, 2.67587, 2.69176],     # Optimal Unicast
    [0.88458, 1.12145, 1.17443, 1.17288, 1.17206, 1.17076],      # Optimal MAPC
    [1.9907,  3.96984, 8.02247, 12.0662, 16.11912, 20.09018],   # UnCo. Broadcast
    [3.77078, 7.43184, 14.99561, 22.58064, 29.95412, 37.32957]  # Co. Broadcast
])

plt.figure(figsize=(10, 6))

for i in range(4):
    plt.plot(user_nums, efficiencies[i],
             marker=markers[i], markersize=10,
             color=colors_rgb[i], linestyle=linestyles[i], linewidth=linewidths[i],
             label=f'{methods[i]}', markeredgewidth=1.5, markeredgecolor='black')

plt.xlabel('Number of Users', fontsize=20)
plt.ylabel('Spectral Efficiency (bits/s/Hz)', fontsize=20)
plt.xticks(user_nums, fontsize=18)
plt.yticks(fontsize=18)
plt.ylim(0, 40)

plt.grid(True, which='both', linestyle='--', alpha=0.6)

plt.title('', fontsize=22, fontweight='bold', pad=20)  # 从16增加到20

plt.legend(loc='upper left', fontsize=16, frameon=True, fancybox=False, edgecolor='black')

plt.tight_layout()

# 保存为 PDF
plt.savefig(f'figs/spectral_efficiency.png', format='png', bbox_inches='tight', dpi=300)
plt.savefig('figs/spectral_efficiency.pdf', format='pdf', bbox_inches='tight')
plt.show()