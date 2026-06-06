from math import log10
from models.mobility_model import MobilityModel

C = 299792458.0  # speed of light in vacuum
M_PI = 3.14159265358979323846

# https://www.nsnam.org/docs/release/3.32/models/html/propagation.html

# TODO: change to VANET propagation model
class FriisPropagationLossModel(object):
    """Friis free-space propagation model (simplified).

    Notes:
        ns-3.32\src\propagation\model\propagation-loss-model.cc
    """
    # ns-3.32\src\propagation\model\propagation-loss-model.cc
    def __init__(self, m_systemLoss=1, m_minLoss=0, frequency=5.9e9):
        super(FriisPropagationLossModel, self).__init__()
        self.m_systemLoss = m_systemLoss
        self.m_minLoss = m_minLoss
        self.m_frequency = frequency
        self.m_lambda = C / frequency

    @staticmethod
    def DbmTomW(dbm):
        """Convert dBm to mW."""
        # mw = pow(dbm/10.0, 10.0)
        mw = pow(10.0, dbm/10.0)
        return mw
    
    @staticmethod
    def DbmFrommW(mw):
        """Convert mW to dBm with floor for non-positive input."""
        if mw <= 0:
            return -120.0
        return log10(mw) * 10.0
    
    # calculate SINR
    def DoCalcRxPower(self, tx_power_dbm, rx: MobilityModel, tx: MobilityModel):
        """Calculate received power (dBm) using Friis model.

        Args:
            tx_power_dbm (float): Transmit power in dBm.
            rx (MobilityModel): Receiver mobility.
            tx (MobilityModel): Transmitter mobility.

        Returns:
            float: Received power in dBm.
        """
        distance = rx.get_distance_from(tx)  # meters
        if distance < 3 * self.m_lambda:
            # print("distance not within the far field region => inaccurate propagation loss value")
            pass
        if distance <= 0:
            return tx_power_dbm - self.m_minLoss

        numerator = self.m_lambda*self.m_lambda
        denominator = 16*M_PI*M_PI*distance*distance*self.m_systemLoss
        lossDb = -10*log10(numerator/denominator)
        return tx_power_dbm - max(lossDb, self.m_minLoss)