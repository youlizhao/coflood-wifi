import random
from typing import Self

import numpy as np

from models.propagation_model import FriisPropagationLossModel
from models.mobility_model import MobilityModel
from device.device_base import MACDeviceBase

import math

# 802.11p
CW0 = 16                              # slots
CWmax = 1024                          # slots

""" Channel state """
class WireState:
    IDLE = 'idle'  # Channel is IDLE, no frame is being transmitted
    TRANSMITTING = 'busy'  # Channel is BUSY, a frame is being written by a net device
    SYNC='sync'
    CONT='contradiction'

class CofloodChannel(object):
    """Channel model with extra sync/contradiction states.
    """
    def __init__(self):
        super(CofloodChannel, self).__init__()
        self.status = WireState.IDLE
        self.frame_id=-1 # this thing is the most confusing naming ive ever seen 
                          # and i have no brain power left for renaming this for now
                          # but i made some notations around to shorten the pain

    def set_busy(self):
        self.status = WireState.TRANSMITTING

    def set_idle(self):
        self.status = WireState.IDLE

    def is_idle(self):
        return self.status == WireState.IDLE

    def is_busy(self):
        return self.status == WireState.TRANSMITTING

    def is_sync(self):
        return self.status == WireState.SYNC

    def is_cont(self):
        """Whether the channel is in contradiction state (invalid sync)."""
        return self.status == WireState.CONT

"""AP and User state constants used by CoFlood nodes."""
class NodeStatus:
    IDLE = 0
    SEND = 1
    RECEIVE = 2
    SYNC_RECE=3
    SYNC_SEND = 4

class CofloodStatus:
    """CoFlood node FSM states."""
    idle = 0
    contention = 1
    hold = 2
    transmission = 3
    sync_receive=4
    sync_send = 5

class CofloodNode(MACDeviceBase):
    """CoFlood node implementing sync/contention/transmission state machine.

    Args:
        node_type (str): Node role, e.g., 'ap' or 'user'.
        frame_length_in_slots (int): Frame length measured in slots.
        mm (MobilityModel): Mobility model for this node. Includes device id currently. 
    """
    def __init__(self, node_type, frame_length_in_slots, mm: MobilityModel):
        super().__init__(node_type, frame_length_in_slots, mm)
        self.pp_model = FriisPropagationLossModel()
        self.channel = CofloodChannel()
        self.tx_power_dbm = -110
        self.rx_power_dbm = -110
        self.busy_threshold = -75
        self.rx_power_threshold = -60
        self.transmission_timer = -1
        self.last_act = CofloodStatus.idle
        self.act = CofloodStatus.idle
        self.frame_id = -1
        self.sync_timer = -1
        self.sync_window = 0

    def ap_select_act(self,ap_leader):
        """Select next action for AP according to CoFlood FSM.

        idle -> contention -> (hold) -> transmission -> contention
        1) ignore difs (FIXME: to add difs as in chenhao's simulation)
        2) always TX, so re-enter the contention state

        Args:
            ap_leader (list[CofloodNode]): APs acting as sync leaders.

        Returns:
            int: Next action from ``CofloodStatus``.
        """
        if self not in ap_leader:
            if self.last_act == CofloodStatus.transmission:
                if self.transmission_timer > 0:
                    self.act = CofloodStatus.transmission
                else:   # transmission_timer = 0
                    self.act = CofloodStatus.idle
                    self.state = NodeStatus.IDLE
                    self.frame_id = -1
            elif self.last_act == CofloodStatus.idle:
                if self.channel.is_sync():
                    self.act = CofloodStatus.sync_receive
                    self.backoff_timer = -1
                    self.sync_timer = self.sync_window
                else:
                    self.act = CofloodStatus.idle
            elif self.last_act == CofloodStatus.sync_receive:
                if self.sync_timer == -1:
                    self.backoff_timer = -1
                    self.sync_timer = self.sync_window
                    self.act = CofloodStatus.sync_receive
                    self.state = NodeStatus.SYNC_RECE
                elif self.sync_timer == 0:
                    self.act = CofloodStatus.transmission
                    self.state = NodeStatus.SEND
                    self._iterate_user_bind_list() # next user to send to, no retransmission
                    self.sync_timer = -1
                    self.transmission_timer = self.frame_length_in_slots
                    self.backoff_timer = -1
                    self.frame_id = self.channel.frame_id
                elif self.sync_timer > 0:
                    if self.channel.is_sync():
                        self.backoff_timer = -1
                        self.act = CofloodStatus.sync_receive
                        self.state = NodeStatus.SYNC_RECE
                    else:
                        self.backoff_timer = -1
                        self.act = CofloodStatus.idle
                        self.state = NodeStatus.IDLE
                        self.sync_timer =-1
                        self.transmission_timer = -1
                        self.frame_id = -1
            else:
                raise Exception("Invalid not-leader Coflood AP state!")
        if self in ap_leader:
            if self.last_act == CofloodStatus.idle:
                if self.channel.is_sync():
                    self.act = CofloodStatus.sync_receive
                    self.backoff_timer = -1
                    self.sync_timer = self.sync_window
                elif self.state == NodeStatus.SEND:
                    self.act = CofloodStatus.hold
                elif self.state == NodeStatus.IDLE:
                    self.act = CofloodStatus.contention
                else:
                    raise Exception("Invalid CSMA.idle state!")
            elif self.last_act == CofloodStatus.contention:
                if self.channel.is_sync():
                    self.act = CofloodStatus.sync_receive
                    self.backoff_timer = -1
                    self.sync_timer = self.sync_window
                elif self.channel.is_idle():
                    if self.backoff_timer > 0:
                        self.act = CofloodStatus.contention
                    else:
                        if self.backoff_timer == -1:
                            self.backoff_timer = np.random.randint(1, self.CW)
                        if self.backoff_timer == 0:
                            self.act = CofloodStatus.sync_send
                            self.state = NodeStatus.SYNC_SEND
                            self.backoff_timer = -1
                elif self.channel.is_busy():
                    self.act = CofloodStatus.hold
                    self.state = NodeStatus.IDLE
                    self.backoff_timer = -1
                    self.sync_timer = -1
                elif self.channel.is_cont():
                    self.act = CofloodStatus.hold
                    self.state = NodeStatus.IDLE
                    self.backoff_timer = -1
                    self.sync_timer = -1

            elif self.last_act == CofloodStatus.hold:
                if self.channel.is_sync():
                    self.act = CofloodStatus.sync_receive
                    self.backoff_timer = -1
                    self.sync_timer = self.sync_window
                    self.backoff_timer = -1
                elif self.channel.is_idle():
                    self.act = CofloodStatus.contention
                elif self.channel.is_busy():
                    self.act = CofloodStatus.hold
            elif self.last_act == CofloodStatus.transmission:
                if self.transmission_timer > 0:
                    self.act = CofloodStatus.transmission
                else:   # transmission_timer = 0
                    self.act = CofloodStatus.hold
                    self.state = NodeStatus.IDLE
                    self.transmission_timer = -1
                    self.frame_id=-1
            elif self.last_act == CofloodStatus.sync_send:
                if self.sync_timer == -1:
                    self.backoff_timer = -1
                    self.sync_timer = self.sync_window
                    self.act = CofloodStatus.sync_send
                    self.state = NodeStatus.SYNC_SEND
                elif self.sync_timer == 0:
                    if self.channel.is_idle():
                        self.act = CofloodStatus.transmission
                        self.state = NodeStatus.SEND
                        self._iterate_user_bind_list() # next user to send to, no retransmission
                        self.sync_timer = -1
                        self.transmission_timer = self.frame_length_in_slots
                        self.backoff_timer = -1
                        self.frame_id = self.mm.dev_id
                    else:
                        self.backoff_timer = -1
                        self.act = CofloodStatus.hold
                        self.state = NodeStatus.IDLE
                        self.sync_timer = -1
                        self.transmission_timer = -1
                        self.frame_id = -1

                elif self.sync_timer > 0:
                    self.act = CofloodStatus.sync_send
                    self.state = NodeStatus.SYNC_SEND
            elif self.last_act == CofloodStatus.sync_receive:
                if self.sync_timer == -1:
                    self.backoff_timer = -1
                    self.sync_timer = self.sync_window
                    self.act = CofloodStatus.sync_receive
                    self.state = NodeStatus.SYNC_RECE
                elif self.sync_timer == 0:
                    self.act = CofloodStatus.transmission
                    self.state = NodeStatus.SEND
                    self._iterate_user_bind_list() # next user to send to, no retransmission
                    self.sync_timer = -1
                    self.transmission_timer = self.frame_length_in_slots
                    self.backoff_timer = -1
                    self.frame_id = self.channel.frame_id
                elif self.sync_timer > 0:
                    if self.channel.is_sync():
                        self.backoff_timer = -1
                        self.act = CofloodStatus.sync_receive
                        self.state = NodeStatus.SYNC_RECE
                    else:
                        self.backoff_timer = -1
                        self.act = CofloodStatus.hold
                        self.state = NodeStatus.IDLE
                        self.sync_timer =-1
                        self.transmission_timer = -1
                        self.frame_id = -1
            else:
                raise Exception("Invalid CSMA state!")
        return self.act

    def ap_execute_act(self, act):
        """Execute the selected action and update timers/state.

        Args:
            act (int): Action from ``CofloodStatus`` selected by ``ap_select_act``.
        """
        assert (self.act == act)
        self.last_act = self.act
        if self.act == CofloodStatus.idle:
            self.tx_power_dbm = self.env_noise_dbm
        elif self.act == CofloodStatus.contention:
            self.tx_power_dbm = self.env_noise_dbm
            if self.backoff_timer>0:
                self.backoff_timer -= 1
        elif self.act == CofloodStatus.hold:
            self.tx_power_dbm = self.env_noise_dbm
        elif self.act == CofloodStatus.transmission:
            self.tx_power_dbm = -8  # FIXME: set the parameter
            self.transmission_timer -= 1
        elif self.act == CofloodStatus.sync_send:
            self.tx_power_dbm = self.env_noise_dbm
            if self.sync_timer>0:
                self.sync_timer -= 1
        elif self.act == CofloodStatus.sync_receive:
            self.tx_power_dbm = self.env_noise_dbm
            if self.sync_timer>0:
                self.sync_timer -= 1

    def ap_co_channel_set_state(self, cs_dict):
        """Update channel state for CoFlood considering sync/tx from neighbors.

        Note:
            FIXME This fucniton ignores ANY MORE THAN 2 APs, and only uses the last AP from iteration.

        Args:
            cs_dict (dict): Visibility map of neighbors for each node.
        """
        
        # if this device has no neighboring user AND ap, skip
        if self not in cs_dict.keys():
            self.channel.status = WireState.IDLE
            return

        other_aps = cs_dict[self] # who i can see (within {_get_cs_relationship::DISTANCE_THRESHOLD})
        sync_num=0
        sync_dev_id=-1
        trans_num=0
        for ap in other_aps:
            if ap.state == NodeStatus.SYNC_SEND:
                sync_num+=1
                sync_dev_id=ap.mm.dev_id
            if ap.state == NodeStatus.SEND:
                trans_num += 1
        if (sync_num>0 and trans_num>0) or (sync_num>1): # have (syncing and trasmitting) or (have 2or more syncing), contradiction
            self.channel.status=WireState.CONT
        elif sync_num==0 and trans_num>0:                # have no syncing and someone transmitting, transmition 
            self.channel.status = WireState.TRANSMITTING 
        elif sync_num == 1 and trans_num == 0:
            self.channel.status = WireState.SYNC         # there's exactly one syncing leader. set its device id as my channel.frame_id
            self.channel.frame_id=sync_dev_id
        elif sync_num == 0 and trans_num == 0:           # nothing happening
            self.channel.status = WireState.IDLE

    def user_reception(self, coflood_ap: list[Self], co_dict: dict):
        """Compute user reception results with binding in CoFlood.

        Groups concurrent transmissions by ``frame_id`` and computes
        multiple power aggregation modes.

        Args:
            coflood_ap (list[Self]): All CoFlood APs.
            co_dict (dict): Visibility map for users/APs.

        Returns:
            list: [concurrent_tx_count, (sum_mw, max_mw, max_minus_rest_mw), tx_ap_list, is_to_self].
        """
        if self.bindded_ap == None:
            # nobody can send to me legally, nor get collided
            return [0, (0.0, 0.0, 0.0), [], False]
        
        concurrent_tx_count = 0
        tx_ap_list: list[Self] = []
        is_to_self = True

        rx_power_sum_mw: float = 0.0
        rx_power_max_mw: float = 0.0
        rx_power_max_minus_interf_mw: float = 0.0

        transmitting_aps = []
        for ap in coflood_ap:
            # if no one around self or this ap is not around self, skip
            assert(coflood_ap is not None)
            if (self not in co_dict.keys()) or (ap not in co_dict[self]):
                continue
            if ap.state == NodeStatus.SEND:
                assert(ap is not None)
                transmitting_aps.append(ap)

        if not transmitting_aps:
            return [0, (0.0, 0.0, 0.0), [], False]

        # Group by frame_id
        tx_groups = {}
        for ap in transmitting_aps:
            frame_id = ap.frame_id
            if frame_id not in tx_groups.keys():
                tx_groups[frame_id] = []
            tx_groups[frame_id].append(ap)
        
        # Is there confliction
        concurrent_tx_count = len(tx_groups)

        # Is it sent to self
        is_to_self = False
        if concurrent_tx_count == 1: # if no confliction
            for ap in transmitting_aps:
                if (self.bindded_ap.mm.dev_id == ap.mm.dev_id) and (ap.user_bind_list[ap.user_bind_list_iterate_index].mm.dev_id == self.mm.dev_id):
                    # (ap is not bindded to self) or (ap not sending to self)
                    is_to_self = True

        # No confliction
        if concurrent_tx_count == 1:
            frame_id, aps = next(iter(tx_groups.items())) # only & first grouop in the dict

            # Receive power of all aps
            rx_powers = []

            for ap in aps:
                rx_power_dbm = self.pp_model.DoCalcRxPower(ap.tx_power_dbm, self.mm, ap.mm)
                rx_power_mw = self.pp_model.DbmTomW(rx_power_dbm)
                rx_powers.append(rx_power_mw)
                tx_ap_list.append(ap)

            # 计算三种模式
            rx_power_sum_mw = sum(rx_powers) # ADD
            rx_power_max_mw = max(rx_powers) # MAX
            # MAX-OTHER
            max_power = max(rx_powers)
            total_others = sum(rx_powers) - max_power
            rx_power_max_minus_interf_mw = max_power - total_others
            
            if rx_power_max_minus_interf_mw < 0:
                rx_power_max_minus_interf_mw = 0.0
        else:
            # confliction, do it simple:
            rx_power_sum_mw = 0.0
            rx_power_max_mw = 0.0
            rx_power_max_minus_interf_mw = 0.0

        rx_power_tuple = (rx_power_sum_mw, rx_power_max_mw, rx_power_max_minus_interf_mw)
        return [concurrent_tx_count, rx_power_tuple, tx_ap_list, is_to_self]
    
    def user_reception_non_binding(self, coflood_ap, co_dict):        
        """Compute user reception without AP-user binding in CoFlood.

        Args:
            coflood_ap (list[Self]): All CoFlood APs.
            co_dict (dict): Visibility map.

        Returns:
            list: [concurrent_tx_count, (sum_mw, max_mw, max_minus_rest_mw), tx_ap].
        """
        concurrent_tx_count = 0
        tx_ap: list[Self] = []
        tx_id=-1
        sync_tx=0

        rx_power_sum_mw: float = 0.0        # 原有方式：叠加
        rx_power_max_mw: float = 0.0        # 新方式：只取最强
        rx_power_max_minus_interf_mw: float = 0.0  # 新方式：最强-其他

        for ap in coflood_ap:
            # if no one around or this one is not around self, skip
            if (self not in co_dict.keys()) or (ap not in co_dict[self]):
                continue
            
            if ap.state == NodeStatus.SEND:
                if tx_id==-1:
                    tx_id=ap.frame_id
                    concurrent_tx_count = concurrent_tx_count + 1
                    tx_ap.append(ap)
                    # First signal → set all power values
                    rx_power_dbm: float = self.pp_model.DoCalcRxPower(ap.tx_power_dbm, self.mm, ap.mm)
                    current_rx_power_mw: float = self.pp_model.DbmTomW(rx_power_dbm)
                    
                    rx_power_sum_mw = current_rx_power_mw
                    rx_power_max_mw = current_rx_power_mw
                    rx_power_max_minus_interf_mw = current_rx_power_mw  # same as max for first
                else:
                    # if current sync leader::mm::dev_id is not the same as before, there are be more than two leaders, 
                    # which means there are more than one leader, there's confliction, concurrent_tx_count>1
                    if tx_id != ap.frame_id:
                        concurrent_tx_count = concurrent_tx_count + 1
                    else:
                        # the frame is from the same sync leader
                        tx_ap.append(ap)
                        # Same frame_id → add to sum, update max, accumulate for interference
                        rx_power_dbm = self.pp_model.DoCalcRxPower(ap.tx_power_dbm, self.mm, ap.mm)
                        current_rx_power_mw = self.pp_model.DbmTomW(rx_power_dbm)
                        
                        rx_power_sum_mw += current_rx_power_mw
                        rx_power_max_mw = max(rx_power_max_mw, current_rx_power_mw)
                        # rx_power_max_minus_interf_mw handled later
            # END of SEND handling

            if ap.state == NodeStatus.SYNC_SEND:
                sync_tx += 1
        # END of for loop

        # Now, rx_power_max_minus_interf_mw: 
        if concurrent_tx_count == 1 and len(tx_ap) > 1:
            rx_powers_mw: list[float] = []
            for ap in tx_ap:
                rx_power_dbm = self.pp_model.DoCalcRxPower(ap.tx_power_dbm, self.mm, ap.mm)
                rx_powers_mw.append(self.pp_model.DbmTomW(rx_power_dbm))
            max_power_mw = max(rx_powers_mw)
            total_others_power_mw = sum(p for p in rx_powers_mw) - max_power_mw
            rx_power_max_minus_interf_mw = max_power_mw - total_others_power_mw
        else:
            rx_power_max_minus_interf_mw = rx_power_max_mw  # or just use max

        # if only one transmission, max_minus_interf = max
        if len(tx_ap) == 1:
            rx_power_max_minus_interf_mw = rx_power_max_mw
        
        # power will not be negative:
        if rx_power_max_minus_interf_mw < 0:
            rx_power_max_minus_interf_mw = 0

        # Original code used rx_power_mw as scalar, now it's a tuple
        rx_power_mw_tuple = (rx_power_sum_mw, rx_power_max_mw, rx_power_max_minus_interf_mw)

        # MODIFIED: But keep return structure same
        return [concurrent_tx_count, rx_power_mw_tuple, tx_ap]