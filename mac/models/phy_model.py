import numpy as np
import math
import random

from models.propagation_model import FriisPropagationLossModel
from device.csma_device import CsmaNode
from device.coflood_device import CofloodNode

ZERO_RX_POWER = -200

snr_per_switcher_coflood = {
    1: "1.00 * np.exp(-11.3*snr) + 4.583e-05",
    2: "0.9938 * np.exp(-0.333*snr)", #
    3: "1.16 * np.exp(-((snr+2.84)/7.26)**2)",
    4: "1.2964*np.exp(-0.2764*snr)",
}
snr_per_switcher_csma = {
    1: " 1.186 * np.exp(-((snr-2.371)/5.738)**2)",
}
class SnrPerMappingCoflood:
    """PER curves for CoFlood under different transmitter counts."""
    @staticmethod
    def get_per(ap_num, snr):
        if ap_num >= 5:
            per_coflood = eval(snr_per_switcher_coflood[ap_num])
        else:
            per_coflood = eval(snr_per_switcher_coflood[ap_num])
        if snr < 0:
            per_coflood = 1.0
        if per_coflood > 1.0:
            per_coflood = 1.0
        return per_coflood

class SnrPerMappingCsma:
    """PER curve for CSMA baseline (single transmitter)."""
    @staticmethod
    def get_per(ap_num, snr):
        per_csma = eval(snr_per_switcher_csma[ap_num])
        if snr < 0:
            per_csma = 1.0
        if per_csma > 1.0:
            per_csma = 1.0
        return per_csma
