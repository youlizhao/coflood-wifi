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
    """Parse TSV-like data for throughput and improvement ratios.

    Args:
        tsv_data (str): Tab-separated numeric matrix as string.

    Returns:
        tuple[np.ndarray, np.ndarray]: throughputs (4 x N), improve ratios (3 x N).
    """
    lines = tsv_data.strip().split('\n')
    data = []
    for line in lines:
        row = list(map(float, line.strip().split('\t')))
        data.append(row)
    data = np.array(data).T 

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

# 设计配色方案（全局）
base_hues = [0.65, 0.52, 0.05, 0.33]  # 蓝、青、绿、黄绿
s = 0.6
l = 0.70
colors_rgb = [hsl_to_rgb(h, s, l) for h in base_hues]  # 柱状图填充色
line_colors_rgb = [hsl_to_rgb(h, s+0.1, 0.55) for h in base_hues[:3]]  # 折线颜色
hatches = ['...', '///', 'xxx', '+++']
markers = ['o', 's', '^']
methods = [
    'Optimal Unicast',
    'Optimal MAPC',
    'Uncooperative Broadcast',
    'Cooperative Broadcast'
]
ratio_labels = methods[:3]

# 主函数：绘制单个子图
def plot_subplot(ax, data, title):
    throughputs, improve_ratios = parse_data(data)
    throughputs /= 2400

    user_match = re.search(r'users=(\d+)', title)
    has_500_user = user_match and int(user_match.group(1)) == 500

    ap_nums = [4, 9, 16, 25, 36]
    bar_width = 0.18
    index = np.arange(len(ap_nums))

    # 柱状图
    ax.grid(True)
    for i, method in enumerate(methods):
        ax.bar(index + i * bar_width, throughputs[i], bar_width,
               label=method, color=colors_rgb[i], edgecolor='black', linewidth=0.8,
               hatch=hatches[i], alpha=0.8)

    # 左 y 轴
    ax.set_xlabel('AP Number', fontsize=14)
    ax.set_ylabel('Throughput\n(#packets / slot)', fontsize=13)
    ax.tick_params(axis='y', labelsize=13)
    ax.set_xticks(index + bar_width * (len(methods) - 1) / 2)
    ax.set_xticklabels(ap_nums)
    ax.tick_params(axis='x', labelsize=13)

    if has_500_user:
        ax.set_ylim(0, 35)
    else:
        ax.set_ylim(0, 7.5)

    # 右 y 轴
    ax2 = ax.twinx()
    ax2.grid(False)
    ax2.set_yscale('log')
    ax2.set_ylabel('Throughput Ratio', fontsize=13)
    ax2.tick_params(axis='y', labelsize=13)
    ax2.axhline(y=1, color='gray', linestyle='--', linewidth=1.5, alpha=0.7, zorder=0)
    if has_500_user:
        ax2.set_ylim(0.5, 260)
    else:
        ax2.set_ylim(0.5, 50)

    # 折线图
    bar_centers = index + bar_width * (len(methods) - 1) / 2
    for i in range(3):
        ax2.plot(bar_centers, improve_ratios[i], marker=markers[i], markersize=6,
                 linestyle='-', color=line_colors_rgb[i], label=ratio_labels[i],
                 linewidth=2, markeredgewidth=1, markeredgecolor='black')

    # 标题
    ax.set_title(title, fontsize=13, fontweight='bold', pad=10)

    return ax, ax2  # 返回主轴和右侧轴用于图例收集

# === 主程序：准备四组数据 ===
prefix = "10m_"
datasets = [
    {
        "data": """
553.26	27.0431262	319.08	46.89068572	8149.76	1.835867559	14961.88
1361.6	9.747914219	626.08	21.19978278	8055.76	1.64761115	13272.76
2393	5.39511074	1086.36	11.88418204	7570.08	1.705464143	12910.5
3658.34	3.391204754	1648.26	7.526834359	7261.86	1.70840253	12406.18
5004.04	2.445420101	2217.38	5.518666174	7099.62	1.723610559	12236.98
        """,
        "title": "Random M-AP, MAC+PHY, #users=100"
    },
    {
        "data": """
615.44	24.466658	357.12	42.16442652	11879.46	1.267545831	15057.76
1502.58	8.878355895	696.24	19.16069172	11739.54	1.136368205	13340.44
2643.04	4.911881773	1210.22	10.72722315	11003	1.179887303	12982.3
4046.64	3.083323449	1822.98	6.844342779	10498.84	1.188426531	12477.1
5518.58	2.230494076	2450.84	5.022424965	10217.76	1.204682827	12309.16
        """,
        "title": "Random M-AP, MAC, #users=100"
    },    
{
        "data": """
551.16	136.1610785	319.44	234.9315677	40655.5	1.845913591	75046.54
1360.58	48.71253436	622.12	106.5345914	39934.08	1.659667632	66277.3
2411.6	26.63358766	1090.08	58.92187729	36714.82	1.74941781	64229.56
3769.36	16.38724876	1658.26	37.24955073	35651.98	1.732566887	61769.44
5351.7	11.44217351	2358.82	25.96004782	34826.78	1.758275672	61235.08
        """,
        "title": "Random M-AP, MAC+PHY, #users=500"
    },
    {
        "data": """
613.12	123.1976775	357.68	211.1802729	59130.74	1.277422877	75534.96
1510.84	44.10934315	695.4	95.83284441	58221.12	1.144638921	66642.16
2663.66	24.24868039	1208.08	53.46520098	53635.46	1.204245102	64590.24
4154.42	14.95369269	1833.9	33.875304	51581.56	1.204382341	62123.92
5895.24	10.44866706	2603.7	23.65764105	50200.74	1.227021753	61597.4
        """,
        "title": "Random M-AP, MAC, #users=500"
    }
]

prefix = "12m_4ap_"
datasets = [
    {
        "data": """
501.16	30.32871738	317.26	47.90878144	6513.78	2.333443868	15199.54
1137.28	10.22434229	569.16	20.43000211	5857.32	1.985198009	11627.94
1928.42	5.52595389	956.22	11.14425551	4804.62	2.217940233	10656.36
2930.3	3.4291779	1375.32	7.306314167	4432.92	2.266794799	10048.52
3890.36	2.479863046	1823.6	5.29039263	3932.64	2.45320192	9647.56
        """,
        "title": "Random M-AP, MAC+PHY, #users=100"
    },
    {
        "data": """
558.42	27.52752409	355.6	43.22812148	10159.84	1.513008079	15371.92
1266.14	9.275814681	635.9	18.46906746	8432.74	1.392724073	11744.48
2155.14	4.996779792	1062.24	10.1377843	7496.52	1.436501203	10768.76
3271.06	3.107011183	1530.76	6.639329483	6748.9	1.505907629	10163.22
4314.52	2.264052548	2038.98	4.790777742	6244.64	1.564269518	9768.3
        """,
        "title": "Random M-AP, MAC, #users=100"
    },
    {
        "data": """
504.16	152.2540067	312.78	245.4133257	32226.46	2.381905428	76760.38
1149.14	49.96639226	563.48	101.8995883	29522.44	1.944906315	57418.38
1936.88	27.58732601	957.3	55.81671367	23721.34	2.252543069	53433.34
2951.92	17.00576574	1416.48	35.43972382	22221.96	2.259011356	50199.66
4143.2	11.70748214	1965.04	24.68470871	20064.04	2.417580906	48506.44
        """,
        "title": "Random M-AP, MAC+PHY, #users=500"
    },
    {
        "data": """
567.6	136.7888654	352.8	220.0718821	50876.18	1.526084702	77641.36
1287.2	45.0383468	630.62	91.93073483	42799.2	1.354543076	57973.36
2162.24	24.97562713	1067.38	50.59425884	37551.64	1.43810763	54003.3
3290.68	15.42673855	1583.02	32.06811032	33857.4	1.499360849	50764.46
4608.94	10.6503708	2191.06	22.40327513	31558.7	1.555416414	49086.92
        """,
        "title": "Random M-AP, MAC, #users=500"
    }
]

prefix = "14_5m_4ap_"
datasets = [
    {
        "data": """
335.92	49.14199809	448.46	36.80992731	4692.34	3.518027253	16507.78
1051.62	11.62069949	621.24	19.67123817	6599.88	1.851633666	12220.56
1494.56	7.406340328	1145.64	9.662040432	4717.64	2.346346902	11069.22
2519.44	4.379465278	1899.32	5.809342291	5377.1	2.051998289	11033.8
3156.64	3.301035278	2249.82	4.631561636	4645.18	2.243224159	10420.18
        """,
        "title": "Random M-AP, MAC+PHY, #users=100"
    },
    {
        "data": """
379.6	44.23603793	502.32	33.42888995	13477.84	1.245896969	16792
1180.96	11.08357607	696.54	18.79182818	9655.36	1.355647019	13089.26
1680.8	6.899619229	1294.94	8.955534619	11079.02	1.046742401	11596.88
2841.84	4.139515244	2134.66	5.510872926	9182.34	1.281137488	11763.84
3557.68	3.142002653	2531.44	4.41576336	10125.14	1.104008438	11178.24 
        """,
        "title": "Random M-AP, MAC, #users=100"
    },
    {
        "data": """
334.34	246.1101274	452.08	182.0130508	23461.44	3.507221211	82284.46
1044.98	58.5464028	609.08	100.4462796	33209.96	1.842212999	61179.82
1501.76	37.01046772	1148.24	48.40524629	23445.18	2.370672351	55580.84
2564.18	21.48945082	1934.76	28.48044202	27162.98	2.028599955	55102.82
3357.94	15.55967051	2398.74	21.78161868	22985.94	2.273060836	52248.44
        """,
        "title": "Random M-AP, MAC+PHY, #users=500"
    },
    {
        "data": """
375.04	223.1228669	504.72	165.7948962	67652.72	1.236905183	83680
1174.56	55.44951301	684.58	95.13684303	48972.42	1.329907323	65128.78
1689.76	34.52512783	1287.76	45.30283593	55390.62	1.053232118	58339.18
2878	20.2580681	2170.84	26.85721656	45776.34	1.273643109	58302.72
3778.24	14.84179936	2694.94	20.80783988	50434.04	1.111865716	56075.88
        """,
        "title": "Random M-AP, MAC, #users=500"
    }
]

# === 开关：True=一行四图，False=2x2 ===
ONE_ROW = False

# === 创建子图（根据开关选择布局）===
if ONE_ROW:
    fig, axes = plt.subplots(1, 4, figsize=(18, 4), dpi=150)  # 更宽更矮
else:
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.3), dpi=150)

# 确保 axes 是一维数组（统一处理）
if ONE_ROW:
    axes_flat = axes  # 已经是 1x4
else:
    axes_flat = axes.flat  # 转为一维

# 存储图例句柄
legend_handles, legend_labels = [], []

# 绘制每个子图
for idx, dataset in enumerate(datasets):
    ax = axes_flat[idx]  # 通用访问

    ax_main, ax_right = plot_subplot(ax, dataset["data"], dataset["title"])

    if idx == 0:
        # 收集图例
        h1, l1 = ax_main.get_legend_handles_labels()
        h2, l2 = ax_right.get_legend_handles_labels()
        legend_handles.extend(h1[:4])
        legend_labels.extend(l1[:4])
        legend_handles.extend(h2)
        legend_labels.extend(l2)

    ax_right.tick_params(axis='y')

# 统一图例
fig.legend(handles=legend_handles, labels=legend_labels,
           loc='lower center',
           bbox_to_anchor=(0.5, -0.12) if not ONE_ROW else (0.5, -0.16),
           ncol=4,
           fontsize=13,
           frameon=True,
           fancybox=False,
           edgecolor='black',
           columnspacing=1.2)

# 布局调整
if ONE_ROW:
    plt.subplots_adjust(top=0.82, bottom=0.15, left=0.05, right=0.95, hspace=0.3, wspace=0.47)
else:
    plt.subplots_adjust(top=0.95, bottom=0.05, left=0.05, right=0.95, hspace=0.29, wspace=0.34)

# 保存
os.makedirs('figs', exist_ok=True)
if ONE_ROW:
    output_name = "simulation_statistics_combined_4x1"
else:
    output_name = "simulation_statistics_combined_2x2"
fig.savefig(f'figs/{prefix}{output_name}.png', format='png', bbox_inches='tight', dpi=300)
fig.savefig(f'figs/{prefix}{output_name}.pdf', format='pdf', bbox_inches='tight', dpi=300)
