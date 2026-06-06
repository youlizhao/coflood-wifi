# -*- coding: utf-8 -*-

from __future__ import division
from __future__ import print_function

from typing import List, Tuple
import numpy as np
import random

from models.mobility_model import MobilityModel

# DEBUG tag and deterministic RNG seeding
DEBUG = True
DEBUG_SEED = 1
if DEBUG:
    random.seed(DEBUG_SEED)
    np.random.seed(DEBUG_SEED)


class MAC_sim_Base(object):
    """Common base for MAC-layer simulations.

    Provides shared data structures, mobility initialization, and
    per-slot orchestration hooks for CSMA and CoFlood simulations.
    """
    def __init__(
        self,
        ap_pos: List[Tuple[float, float]],
        user_pos: List[Tuple[float, float]],
        frame_time: float,
        slot_time: float,
        superposition_mode,
        per_on: bool = False,
    ) -> None:
        # basic parameters
        self.ap_pos = ap_pos
        self.user_pos = user_pos
        self.slot_time = slot_time
        self.frame_time = frame_time
        self.frame_length_in_slots = round(self.frame_time / self.slot_time)
        self.superposition_mode = superposition_mode
        self.per_on = per_on
        self.curr_timeslot: float = 0.0

        # node number
        self.num_user = len(self.user_pos)
        self.num_ap = len(self.ap_pos)

        # mobility models
        self.mm_user = [MobilityModel(i, pos) for i, pos in enumerate(self.user_pos)]
        self.mm_ap = [MobilityModel(i, pos) for i, pos in enumerate(self.ap_pos)]

        # common statistics and buffers
        self.rx_pkt_num_csma = [0] * self.num_user
        self.rx_pkt_num_coflood = [0] * self.num_user
        self.rx_pkt_num_csma_per = [0] * self.num_user
        self.rx_pkt_num_coflood_per = [0] * self.num_user
        self.collision_pkt_num_csma = [0] * self.num_user
        self.collision_pkt_num_coflood = [0] * self.num_user
        self.per_pkt_loss_num_csma = [0] * self.num_user
        self.per_pkt_loss_num_coflood = [0] * self.num_user
        self.rx_pkt_ap_coflood = [[] for _ in range(self.num_user)]
        self.rx_pkt_ap_csma = [[] for _ in range(self.num_user)]
        self.snr_cdl_coflood = []
        self.snr_cdl_csma = []

        # placeholders to be set by subclasses
        self.csma_user = []
        self.csma_ap = []
        self.coflood_user = []
        self.coflood_ap = []
        self.cs_dict = {}
        self.co_dict = {}
        self.ap_leader = []

    def _coflood_ap_step(self):
        """Advance all CoFlood APs by one slot following their FSM."""
        acts = [0] * self.num_ap
        for ap in self.coflood_ap:
            print(f"AP {ap.mm.dev_id}")
            ap.ap_co_channel_set_state(self.co_dict)
            print(f"channel state {ap.channel.status}")
        for ap in self.coflood_ap:
            print(f"AP {ap.mm.dev_id}")
            act = ap.ap_select_act(self.ap_leader)
            print(f"backoff_timer {ap.backoff_timer}")
            print(f"transmission_timer {ap.transmission_timer}")
            print(f"sync_timer {ap.sync_timer}")
            print(f"act {act}")
            print(f"frame_id {ap.frame_id}")
            acts[ap.mm.dev_id] = act
        for ap in self.coflood_ap:
            ap.ap_execute_act(acts[ap.mm.dev_id])

    def _csma_ap_step(self):
        """Advance all CSMA APs by one slot following their FSM."""
        print(f"time {self.curr_timeslot}")
        acts = [0] * self.num_ap
        for ap in self.csma_ap:
            print(f"AP {ap.mm.dev_id}")
            ap.ap_cs_channel_set_state(self.cs_dict)
            print(f"channel state {ap.channel.status}")
        for ap in self.csma_ap:
            print(f"AP {ap.mm.dev_id}")
            act = ap.ap_select_act()
            print(f"backoff_timer {ap.backoff_timer}")
            print(f"transmission_timer {ap.transmission_timer}")
            print(f"act {act}")
            acts[ap.mm.dev_id] = act
        for ap in self.csma_ap:
            ap.ap_execute_act(acts[ap.mm.dev_id])

    # to be implemented by subclasses
    def _coflood_user_timeslot(self, user, buffer):
        """Hook: record one-slot reception state for a CoFlood user.

        Args:
            user: User node.
            buffer (list): Per-user buffer to accumulate slot events.
        """
        raise NotImplementedError

    def _csma_user_timeslot(self, user, buffer):
        """Hook: record one-slot reception state for a CSMA user.

        Args:
            user: User node.
            buffer (list): Per-user buffer to accumulate slot events.
        """
        raise NotImplementedError

    def run(self, start_time: int, end_time: int):
        """Run the simulation loop.

        Args:
            start_time (int): Start timestamp in ms.
            end_time (int): End timestamp in ms (exclusive).
        """
        print("AP Position: ")
        for ap in self.csma_ap:
            print(f"{ap.mm.position}, ")
        print("user Position: ")
        for user in self.csma_user:
            print(f"{user.mm.position}, ")

        self.curr_timeslot = start_time
        self.per_on = True

        co_rx_slot_sample_buffer = [[]] * len(self.coflood_user)
        cs_rx_slot_sample_buffer = [[]] * len(self.csma_user)

        while self.curr_timeslot < end_time:
            self.curr_timeslot = round(self.slot_time + self.curr_timeslot, 2)

            # 1) Co-flood system
            self._coflood_ap_step()
            for user in self.coflood_user:
                self._coflood_user_timeslot(user, co_rx_slot_sample_buffer)

            # 2) CSMA/CA
            self._csma_ap_step()
            for user in self.csma_user:
                self._csma_user_timeslot(user, cs_rx_slot_sample_buffer)
