# CoFlood: Cooperative Wi-Fi Broadcast with Fine-Grained Channel Estimation

This repository contains the simulation code for **CoFlood**, a cooperative multi-AP broadcast scheme that leverages fine-grained channel estimation to improve Wi-Fi broadcast throughput. The simulator compares CoFlood against baselines in both the physical layer and the link layer.

We have published two papers:

- **Lizhao You**, Yizhe Wang, Shuoling Liu, Yihua Tan, Zhaorui Wang\*, and Soung Chang Liew, "Improving Cooperative Wi-Fi Broadcast with Fine-Grained Channel Estimation," in *IEEE Transactions on Mobile Computing*, vol. 25, no. 3, pp. 3616–3633, March 2026.

- **Lizhao You**, Shuoling Liu, Wenjun Xie, Zhaorui Wang\*, Yihua Tan, and Soung Chang Liew, "Improving Cooperative Wi-Fi Broadcast with Fine-Grained Channel Estimation," in *IEEE/ACM IWQoS 2024*, pp. 1–10.

You can refer to these papers for technical details.

## BibTeX

If you use this code in your research, please cite our TMC paper:

```bibtex
@article{you2026improving,
  author  = {Lizhao You and Yizhe Wang and Shuoling Liu and Yihua Tan and Zhaorui Wang and Soung Chang Liew},
  title   = {Improving Cooperative {Wi-Fi} Broadcast with Fine-Grained Channel Estimation},
  journal = {IEEE Transactions on Mobile Computing},
  volume  = {25},
  number  = {3},
  pages   = {3616--3633},
  year    = {2026},
  doi     = {10.1109/TMC.2025.3620366}
}
```

## Repository Structure

```
├── phy/                    # PHY-layer simulation
├── mac/                    # MAC-layer simulation
│   ├── run_output.py       # Main entry point
│   ├── mac_sim/            # MAC simulation engine
│   │   ├── sim_mac_wifi.py              # Binding mode (baseline)
│   │   └── sim_mac_wifi_non_binding.py  # Non-binding mode (CoFlood)
│   ├── device/             # Device models (CoFlood, CSMA)
│   ├── models/             # PHY, propagation, mobility models
│   └── helper/             # Plotting scripts
├── requirements.txt
└── LICENSE
```

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run MAC-layer simulation
cd mac
python run_output.py
```

The entry script `mac/run_output.py` runs a 4-AP, 100-user scenario comparing CoFlood (non-binding cooperative broadcast) against a binding-mode baseline and CSMA/CA. Edit the script to adjust AP count, user count, or other parameters.

## License

This project is licensed under the MIT License — see [LICENSE](LICENSE) for details.
**Patent Notice:** This software may be covered by patents owned by Xiamen University. This license does not grant any patent rights. For patent-related inquiries, please contact the Technology Transfer Office, Xiamen University (厦门大学科技成果转移转化中心).
