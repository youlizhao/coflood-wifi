import random

import numpy as np
from typing import Self

from models.propagation_model import FriisPropagationLossModel
from models.mobility_model import MobilityModel
from device.device_base import MACDeviceBase

import math

# 802.11p
CW0 = 16                                # slots
CWmax = 1024                          # slots

"""Channel state constants for CSMA.
"""
class WireState:
    IDLE = 'idle'  # Channel is IDLE, no frame is being transmitted
    TRANSMITTING = 'busy'  # Channel is BUSY, a frame is being written by a net device

class CsmaChannel(object):
    r"""Simplified CSMA channel state model.

    Notes:
        ns-3.32\src\csma\model\csma-channel.cc
    """
    def __init__(self):
        super(CsmaChannel, self).__init__()
        self.status = WireState.IDLE

    def set_busy(self):
        self.status = WireState.TRANSMITTING

    def set_idle(self):
        self.status = WireState.IDLE

    def is_idle(self):
        return self.status == WireState.IDLE

    def is_busy(self):
        return self.status != WireState.IDLE

"""AP and User state constants."""
class NodeStatus:
    IDLE = 0
    SEND = 1
    RECEIVE = 2

class CsmaStatus:
    """CSMA node FSM states."""
    idle = 0
    contention = 1
    hold = 2
    transmission = 3

class CsmaNode(MACDeviceBase):
    """CSMA/CA node with a simple state machine.

    Args:
        node_type (str): Node role, e.g., 'ap' or 'user'.
        frame_length_in_slots (int): Frame length measured in slots.
        mm (MobilityModel): Mobility model for this node. Includes device id currently.
    """
    def __init__(self, node_type, frame_length_in_slots, mm: MobilityModel):
        super().__init__(node_type, frame_length_in_slots, mm)
        self.pp_model = FriisPropagationLossModel()
        self.channel = CsmaChannel()
        self.transmission_timer = 0
        self.last_act = CsmaStatus.idle
        self.act = CsmaStatus.idle
        
    

    def ap_select_act(self):
        """select action of CSMA/CA accordingly to the state machine
        idle -> contention -> (hold) -> transmission -> contention
        1) ignore difs (FIXME: to add difs as in chenhao's simulation)
        2) always TX, so re-enter the contention state

        Returns:
            int: Next action from ``CsmaStatus``.
        """
        if self.last_act == CsmaStatus.idle:
            if self.state == NodeStatus.SEND:
                self.act = CsmaStatus.hold
            elif self.state == NodeStatus.IDLE:
                self.act = CsmaStatus.contention
            else:
                raise Exception("Invalid CSMA.idle state!")
        elif self.last_act == CsmaStatus.contention:
            if self.channel.is_idle():
                if self.backoff_timer > 0:
                    self.act = CsmaStatus.contention
                else:
                    if self.backoff_timer == -1:
                        self.backoff_timer = np.random.randint(1, self.CW)
                    if self.backoff_timer == 0:
                        self.act = CsmaStatus.transmission
                        self.state = NodeStatus.SEND
                        self._iterate_user_bind_list() # next user to send to, no retransmission
                        self.transmission_timer = self.frame_length_in_slots
                        self.backoff_timer = -1
            elif self.channel.is_busy():
                self.act = CsmaStatus.hold
                self.backoff_timer = -1
        elif self.last_act == CsmaStatus.hold:
            if self.channel.is_idle():
                self.act = CsmaStatus.contention
            elif self.channel.is_busy():
                self.act = CsmaStatus.hold
        elif self.last_act == CsmaStatus.transmission:
            if self.transmission_timer > 0:
                self.act = CsmaStatus.transmission
            else:   # transmission_timer = 0
                self.act = CsmaStatus.hold
                self.state = NodeStatus.IDLE
        else:
            raise Exception("Invalid CSMA state!")
        return self.act

    def ap_execute_act(self, act):
        """do the action: act

        Args:
            act (int): Action from ``CsmaStatus`` selected by ``ap_select_act``.
        """
        assert (self.act == act)
        self.last_act = self.act
        if self.act == CsmaStatus.idle:
            self.tx_power_dbm = self.env_noise_dbm
        elif self.act == CsmaStatus.contention:
            self.tx_power_dbm = self.env_noise_dbm
            if self.backoff_timer>0:
                self.backoff_timer -= 1
        elif self.act == CsmaStatus.hold:
            self.tx_power_dbm = self.env_noise_dbm
        elif self.act == CsmaStatus.transmission:
            self.tx_power_dbm = -8  # FIXME: set the parameter
            self.transmission_timer -= 1

    def ap_cs_channel_set_state(self, cs_dict):
        """Update channel state based on neighboring AP transmissions.

        Uses a simplified model: only in-range APs are considered busy-makers.

        Args:
            cs_dict (dict): Mapping of AP to in-range APs/users.
        """
        if self not in cs_dict.keys():
            self.channel.status = WireState.IDLE
            return

        other_aps = cs_dict[self]
        for ap in other_aps:
            if ap.state == NodeStatus.SEND:
                self.channel.status = WireState.TRANSMITTING
                return
        self.channel.status = WireState.IDLE

    def user_reception(self, csma_ap: list[Self], cs_dict: dict):
        """Evaluate downlink reception for a bound user.

        Args:
            csma_ap (list[Self]): All CSMA AP nodes.
            cs_dict (dict): Visibility map of in-range APs per user.

        Returns:
            list: [concurrent_tx_count, rx_power_dbm, tx_aps, is_to_self].
        """
        # check if there are multiple in-range APs transmitting
        concurrent_tx_count = 0
        tx_ap = None
        tx_aps = []
        is_to_self: bool = True
        for ap in csma_ap:
            if self not in cs_dict.keys(): # self not around anything 
                continue
            if ap not in cs_dict[self]: # ap not around self
                continue
            if ap.state != NodeStatus.SEND: # ap not sending
                continue
            concurrent_tx_count = concurrent_tx_count + 1
            if (self.bindded_ap == None) or (self.bindded_ap.mm.dev_id != ap.mm.dev_id) or (ap.user_bind_list[ap.user_bind_list_iterate_index].mm.dev_id != self.mm.dev_id):
                # (no ap bindded at all?) or (ap is not bindded to self) or (ap not sending to self)
                is_to_self = False
            
            # all above satisfied, self receive correctly
            tx_aps.append(ap)
            tx_ap = ap

        rx_power_dbm = 0
        if concurrent_tx_count == 1:
            rx_power_dbm = self.pp_model.DoCalcRxPower(tx_ap.tx_power_dbm, self.mm, tx_ap.mm)

        return [concurrent_tx_count, rx_power_dbm, tx_aps, is_to_self]

    def user_reception_non_binding(self, csma_ap: list[Self], cs_dict: dict):
        """Evaluate downlink reception without AP-user binding.

        Args:
            csma_ap (list[Self]): All CSMA AP nodes.
            cs_dict (dict): Visibility map of in-range APs per user.

        Returns:
            list: [tx_ap_num, rx_power_dbm, ap_rec].
        """
        # check if there are multiple in-range APs transmitting
        tx_ap_num = 0
        tx_ap = None
        ap_rec = []
        for ap in csma_ap:
            if self in cs_dict.keys() and ap in cs_dict[self] and ap.state == NodeStatus.SEND:
                ap_rec.append(ap)
                tx_ap_num = tx_ap_num + 1
                tx_ap = ap

        rx_power_dbm = 0
        if tx_ap_num == 1:
            rx_power_dbm = self.pp_model.DoCalcRxPower(tx_ap.tx_power_dbm, self.mm, tx_ap.mm)

        return [tx_ap_num, rx_power_dbm,ap_rec]
