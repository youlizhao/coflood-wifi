# -*- coding: utf-8 -*-

""" MAC simulation for dense WiFi deployment
Date: 2023.4.8, 2023.7.16
Author: Wenjun Xie, Lizhao You
reference: High-Rate WiFi Broadcasting in Crowded Scenarios via Lightweight Coordination of Multiple Access Points
"""

from __future__ import division
from __future__ import print_function

from contextlib import redirect_stderr, redirect_stdout
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import io
import traceback
from typing import List, Optional, Tuple
from tqdm import tqdm
from concurrent.futures import ProcessPoolExecutor, as_completed

#import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.animation as animation
import numpy as np
from decimal import Decimal
import random
import math

from models.mobility_model import *
from device.csma_device import CsmaNode
from device.coflood_device import CofloodNode
from models.phy_model import SnrPerMappingCsma, SnrPerMappingCoflood
from mac_sim.sim_mac_base import MAC_sim_Base


# np.random.seed(15)  # 13, 15, 23, 71, 1000, 7000
class SignalSuperpositionMode(Enum):
    ADD = 1
    MAX_MINUS_REST = 2
    MAX = 3
    def __str__(self):
        return self.name.upper()
    def __format__(self, format_spec):
        match format_spec:
            case 'upper':
                return self.name.upper()
            case 'lower':
                return self.name.lower()
            case 'title':
                return self.name.capitalize()
            case 'value':
                return str(self.value)
            case _:
                return str(self)

@dataclass
class MACSimConfig:
    """Configuration for binding-mode MAC simulation.

    Attributes:
        ap_pos: AP coordinates.
        user_pos: User coordinates.
        main_ap: List of AP ids acting as sync leaders in CoFlood.
        frame_time: Frame duration in ms.
        slot_time: Slot duration in ms.
        superposition_mode: How signals combine at the receiver.
        use_64qam: Enable 64QAM shortening for CSMA frames.
        per_on: Enable PER modeling.
        sense_distance_threshold: Visibility threshold (meters).
        site: Optional site tag.
    """
    # network topology
    ap_pos: List[Tuple[float, float]]
    user_pos: List[Tuple[float, float]]
    main_ap: List[int]  # dev_id 列表

    # time and frame parameters
    frame_time: float  # ms
    slot_time: float    # ms

    # phy layer & modes
    superposition_mode: SignalSuperpositionMode = SignalSuperpositionMode.MAX
    use_64qam: bool = False # used for switch on the simulation of the Gain effect of 64QAM on CSMA transmission. 
    per_on: bool = True

    # visible distance threshold
    sense_distance_threshold: float = 14.5
    
    # for ap distribution model
    site: Optional[str] = None

    def __post_init__(self):
        if not isinstance(self.superposition_mode, SignalSuperpositionMode):
            raise ValueError("superposition_mode must be a SignalSuperpositionMode enum")

class MAC_sim(MAC_sim_Base):
    def __init__(self, config: MACSimConfig):
        self.config = config
        super().__init__(
            ap_pos=config.ap_pos,
            user_pos=config.user_pos,
            frame_time=config.frame_time,
            slot_time=config.slot_time,
            superposition_mode=config.superposition_mode,
            per_on=config.per_on,
        )

        # frame size (for 64QAM)
        self.use_64qam = config.use_64qam
        frame_length_in_slots_csma = self.frame_length_in_slots // 4 if self.use_64qam else self.frame_length_in_slots   # only effective for csma when use_64qam enabled 

        # node lists
        self.csma_user = [CsmaNode('user', frame_length_in_slots_csma, mm) for mm in self.mm_user]
        self.csma_ap = [CsmaNode('ap', frame_length_in_slots_csma, mm) for mm in self.mm_ap]
        self.coflood_user = [CofloodNode('user', self.frame_length_in_slots, mm) for mm in self.mm_user]
        self.coflood_ap = [CofloodNode('ap', self.frame_length_in_slots, mm) for mm in self.mm_ap]

        # user relationships
        self.SENSE_DISTANCE_THRESHOLD = config.sense_distance_threshold
        self.cs_dict = self._get_ap_user_relationship(self.csma_ap, self.csma_user)
        self.co_dict = self._get_ap_user_relationship(self.coflood_ap, self.coflood_user)

        # statistics are prepared in base class

        # main AP list
        self.ap_leader = [ap for ap in self.coflood_ap if ap.mm.dev_id in config.main_ap]

    def _get_ap_user_relationship(self, ap_list: list, user_list: list) -> dict:
        """Build AP-AP sensing and AP-user binding relations.

        Also registers each user to its closest in-range AP as the bound AP.

        Args:
            ap_list (list): List of AP nodes.
            user_list (list): List of user nodes.

        Returns:
            dict: Map of node -> list of in-range nodes.
        """
        cs_dict = {} # dict: {Node:Node}
        for i in ap_list:
            for j in ap_list:
                if  i!= j:
                    if i.mm.get_distance_from(j.mm) < self.SENSE_DISTANCE_THRESHOLD:
                        if i not in cs_dict.keys():
                            cs_dict[i] = [j]
                        else:
                            cs_dict[i].append(j)

        for user in user_list:
            closest_ap = None #: Node
            minimum_distance: int = user.mm.get_distance_from(ap_list[0].mm)
            for ap in ap_list:
                current_ap_distance: float = user.mm.get_distance_from(ap.mm)
                if current_ap_distance < self.SENSE_DISTANCE_THRESHOLD:
                    if minimum_distance > current_ap_distance:
                        minimum_distance = current_ap_distance
                        closest_ap = ap
                    if user not in cs_dict.keys():
                        cs_dict[user] = [ap]
                    else:
                        cs_dict[user].append(ap)

            # choose and set user's best ap friend :)
            if (len(cs_dict[user]) == 0) or (closest_ap is None): # (no friend :( ) or (should not happen)
                print("no friend")
                continue
            print("yes friend")
            user.bindded_ap = closest_ap # TODO user should only recognise this ap as receive. which will be amplified if it's a coflood node
            closest_ap.register_user(user)
        return cs_dict

    def _process_rx_frame_buffer_csma(self, user: CsmaNode, rx_slot_sample_buffer: list, per_on: bool) -> None:
        """Process buffered per-slot events into MAC/PER statistics (CSMA).

        A chunk approximates one packet window; we split by 4 per frame.

        Args:
            user (CsmaNode): Current user.
            rx_slot_sample_buffer (list): Per-user slot event buffer.
            per_on (bool): Whether to apply PER.
            
        Returns:
            nothing. statistics are saved to properties held by self during the process.
        """
        user_rx_slot_samples = rx_slot_sample_buffer[user.mm.dev_id]
        if len(user_rx_slot_samples) == 0:
            return
        
        # Split into ~4 chunks (each representing one packet)
        chunk_num = int(len(user_rx_slot_samples) / ((self.frame_time/ self.slot_time)/4))
        if self.use_64qam:
            chunk_num *= 4
        chunk_size: int = int(len(user_rx_slot_samples) // chunk_num)
        
        rx_pkt_chunks = [user_rx_slot_samples[i:i + chunk_size] 
                        for i in range(0, len(user_rx_slot_samples), chunk_size)]

        for current_chunk in rx_pkt_chunks:
            if len(current_chunk) == 0:
                continue

            # Initialize flags for this chunk (packet)
            has_collision = False
            is_valid_for_me = False
            rx_power_dbm = 0.0
            tx_aps = []

            # Analyze all events in this chunk
            for slot_event in current_chunk:
                [concurrent_tx_count, power_dbm, aps, is_to_self] = slot_event

                # confliction
                if concurrent_tx_count > 1:
                    has_collision = True

                # record last effective signal
                if concurrent_tx_count == 1:
                    rx_power_dbm = power_dbm
                    tx_aps = aps
                    if is_to_self:
                        is_valid_for_me = True

            # MAC Level:
            if has_collision:
                print(f'{user.mm.position}')
                print("collision")
                self.collision_pkt_num_csma[user.mm.dev_id] += 1
            elif not is_valid_for_me:
                # no confliction, but also not for me
                pass
            else:
                # it's for me
                self.rx_pkt_num_csma[user.mm.dev_id] += 1
                snr = rx_power_dbm - user.env_noise_dbm
                print('csma')
                print(f"snr {snr}")
                print(f'{user.mm.position}')

                successful_send = True
                if per_on:
                    success_rate = SnrPerMappingCsma.get_per(1, snr)
                    print(f'csma__ {success_rate}')
                    if random.random() < success_rate:
                        self.per_pkt_loss_num_csma[user.mm.dev_id] += 1
                        successful_send = False

                if successful_send:
                    self.rx_pkt_num_csma_per[user.mm.dev_id] += 1

                self.rx_pkt_ap_csma[user.mm.dev_id].append(tx_aps)
                print(f"csma Success {self.rx_pkt_num_csma[user.mm.dev_id]}")

    def _process_rx_frame_buffer_coflood(self, user: CofloodNode, rx_slot_sample_buffer: list, per_on: bool) -> None:
        """
        Process the received event buffer for CoFlooding protocol.
        
        Each chunk (approximated by dividing the event list into 4) represents one packet transmission window.
        A valid reception requires:
        - No collision (concurrent_tx_count == 1): only one frame_id is transmitted
        - is_to_self == True: the transmission is intended for this user
        If valid, physical-layer PER is evaluated based on combined signal strength (via superposition mode).

        Args:
            user (CofloodNode): The user node being processed.
            rx_slot_sample_buffer (list): Per-node list of received events. 
                                        Each event is [concurrent_tx_count, rx_power_mw_tuple, tx_aps, is_to_self]
            per_on (bool): Whether to apply physical-layer PER model.

        Side Effects:
            Updates statistics:
            - collision_pkt_num_coflood: count of collided packets
            - rx_pkt_num_coflood: count of conflict-free reception attempts
            - per_pkt_loss_num_coflood: count of attempts failed due to PER
            - rx_pkt_num_coflood_per: count of successfully received packets
            - snr_cdl_coflood: recorded SNR values
            - rx_pkt_ap_coflood: list of transmitting APs for successful receptions
        """
        user_rx_slot_samples = rx_slot_sample_buffer[user.mm.dev_id]
        if len(user_rx_slot_samples) == 0:
            return
        
        print('coflood:')

        # Divide the event sequence into ~4 time slots (each approximates one packet window)
        chunk_num = int(len(user_rx_slot_samples) / ((self.frame_time/ self.slot_time)/4))
        chunk_size: int = int(len(user_rx_slot_samples) // chunk_num)
        
        rx_chunks = [user_rx_slot_samples[i:i + chunk_size] for i in range(0, len(user_rx_slot_samples), chunk_size)]

        for current_chunk in rx_chunks:
            if len(current_chunk) == 0:
                continue

            # Initialize chunk-level state
            has_collision = False
            chunk_is_to_user = False
            rx_power_sum_mw = 0
            rx_power_max_mw = 0
            rx_power_max_minus_interf_mw = 0
            tx_aps = None
            snr = 0.0

            # Analyze all events in this time slot
            for slot_event in current_chunk:
                [concurrent_tx_count, rx_power_tuple, aps, is_to_self] = slot_event

                # If any event shows multiple frame_id transmissions → collision
                if concurrent_tx_count > 1:
                    has_collision = True

                # If this event is intended for this user, mark it
                if is_to_self:
                    chunk_is_to_user = True

                # Record signal power (only valid if no collision and is_to_self later)
                if concurrent_tx_count == 1:
                    [rx_power_sum_mw, rx_power_max_mw, rx_power_max_minus_interf_mw] = rx_power_tuple
                    tx_aps = aps  # Last valid transmitting group

            if has_collision:
                # Collision: multiple frame_id transmissions detected
                print(f'collision: {user.mm.position}')
                self.collision_pkt_num_coflood[user.mm.dev_id] += 1
            elif not chunk_is_to_user:
                # No collision, but not for this user → ignore (not a collision, not a success)
                pass
            else:
                # Valid reception attempt: no collision and intended for this user
                self.rx_pkt_num_coflood[user.mm.dev_id] += 1

                match self.superposition_mode:
                    case SignalSuperpositionMode.ADD:
                        rx_power_mw = rx_power_sum_mw
                    case SignalSuperpositionMode.MAX:
                        rx_power_mw = rx_power_max_mw
                    case SignalSuperpositionMode.MAX_MINUS_REST:
                        rx_power_mw = rx_power_max_minus_interf_mw
                    case _:
                        # Fallback: use sum
                        rx_power_mw = rx_power_sum_mw

                # Convert to dBm and calculate SNR
                snr = user.pp_model.DbmFrommW(rx_power_mw) - user.env_noise_dbm
                self.snr_cdl_coflood.append(snr)

                # Debug output
                print('coflood:')
                for ap in tx_aps:
                    print(f'AP position: {ap.mm.position}')
                print(f'User position: {user.mm.position}')
                print(f'SNR: {snr:.2f} dB')

                # Physical-layer error via PER model
                successful = True
                if per_on:
                    num_transmitters = len(tx_aps)
                    if self.superposition_mode == SignalSuperpositionMode.MAX:
                        # this is because when ADD mode with binding, 
                        # we assume that other will not interfere 
                        # therefore the PER curve should be the same as 802.11 curve. 
                        per = SnrPerMappingCsma.get_per(1, snr) 
                    else:
                        per = SnrPerMappingCoflood.get_per(num_transmitters, snr)
                    print(f'coflood__ PER={per:.4f}')
                    if random.random() < per:
                        self.per_pkt_loss_num_coflood[user.mm.dev_id] += 1
                        successful = False

                if successful:
                    self.rx_pkt_num_coflood_per[user.mm.dev_id] += 1

                # Record transmitting APs
                self.rx_pkt_ap_coflood[user.mm.dev_id].append(tx_aps)
                print(f"coflood Success {self.rx_pkt_num_coflood[user.mm.dev_id]}")

    def _coflood_user_timeslot(self, user, buffer):
        """Record one-slot reception state for a bound CoFlood user."""
        print(f"user {user.mm.dev_id}")
        [concurrent_tx_count, rx_power_mw_tuple, tx_aps, is_to_self] = user.user_reception(self.coflood_ap, self.co_dict)
        if concurrent_tx_count > 0:
            buffer[user.mm.dev_id].append([concurrent_tx_count, rx_power_mw_tuple, tx_aps, is_to_self])
        else:
            self._process_rx_frame_buffer_coflood(user, buffer, self.per_on)
            buffer[user.mm.dev_id] = []

    def _csma_user_timeslot(self, user, buffer):
        """Record one-slot reception state for a bound CSMA user."""
        print(f"user {user.mm.dev_id}")
        [concurrent_tx_count, rx_power_dbm, tx_aps, is_to_self] = user.user_reception(self.csma_ap, self.cs_dict)
        if concurrent_tx_count > 0:
            buffer[user.mm.dev_id].append([concurrent_tx_count, rx_power_dbm, tx_aps, is_to_self])
        else:
            self._process_rx_frame_buffer_csma(user, buffer, self.per_on)
            buffer[user.mm.dev_id] = []

def check_loc(x,y,hall_size,edge_size):
    # return (x<edge_size) or (x>hall_size-edge_size) or (y<edge_size) or (y>hall_size-edge_size)
    return (x < edge_size)

# 并行
def _single_run(args):
    """Worker entry to run a single simulation instance.

    Args:
        args (tuple): Packed parameters for one simulation run.

    Returns:
        dict: Aggregated statistics and logs for the run.
    """
    log_buf = io.StringIO()

    try:
        with redirect_stdout(log_buf), redirect_stderr(log_buf):
            (
                ap_num, main_ap, frame_time, slot_time,
                simulation_time, user_num, hall_size, site, superposition_mode, use_64qam
            ) = args

            # AP location
            ap_num_per_row = int(sqrt(ap_num))
            gap = hall_size / (ap_num_per_row * 2)
            x = np.linspace(gap, hall_size - gap, ap_num_per_row)
            y = np.linspace(gap, hall_size - gap, ap_num_per_row)
            ap_pos = [(xi, yj) for xi in x for yj in y]

            # user location
            ux = np.random.uniform(0, hall_size, user_num)
            uy = np.random.uniform(0, hall_size, user_num)
            user_pos = list(zip(ux, uy))

            # config init struct
            config = MACSimConfig(
                ap_pos=ap_pos,
                user_pos=user_pos,
                main_ap=main_ap,
                frame_time=frame_time,
                slot_time=slot_time,
                superposition_mode=superposition_mode,
                use_64qam=use_64qam,  # 可根据需要设为 True
                per_on=True,
                site=site
            )

            sim = MAC_sim(config)
            sim.run(0, end_time=simulation_time)

            return {
                'rx_pkt_num_csma_per':              sum(sim.rx_pkt_num_csma_per),
                'rx_pkt_num_csma':                  sum(sim.rx_pkt_num_csma),
                'collision_pkt_num_csma':           sum(sim.collision_pkt_num_csma),
                'per_pkt_loss_num_csma':            sum(sim.per_pkt_loss_num_csma),

                'rx_pkt_num_coflood_per':           sum(sim.rx_pkt_num_coflood_per),
                'rx_pkt_num_coflood':               sum(sim.rx_pkt_num_coflood),
                'collision_pkt_num_coflood':        sum(sim.collision_pkt_num_coflood),
                'per_pkt_loss_num_coflood':         sum(sim.per_pkt_loss_num_coflood),

                'snr_cdl_coflood':                  sim.snr_cdl_coflood,
                'snr_cdl_csma':                     sim.snr_cdl_csma,
                'superposition_mode':               str(sim.superposition_mode),
                'log':                              log_buf.getvalue(),
            }

    except Exception as e:
        traceback_txt = traceback.format_exc()
        return {
            'error': f"{traceback_txt}\n{str(e)}",
            'log': log_buf.getvalue(),
        }

def run1_parallel(
        ap_num, main_ap, superposition_mode: SignalSuperpositionMode,
        iter_num, max_workers=30, user_num = None, use_64qam: bool = False,
        notation: str = None
):
    """Run multiple simulations in parallel and aggregate results.

    Args:
        ap_num (int): Number of APs (perfect square).
        main_ap (list[int]): Sync leader AP ids.
        superposition_mode (SignalSuperpositionMode): Signal combining mode.
        iter_num (int): Number of runs.
        max_workers (int): Max parallel workers.
        user_num (int|None): Number of users; defaults by AP count when None.
        use_64qam (bool): Enable 64QAM for CSMA.
        notation (str|None): Extra note written to results.

    Returns:
        int: Number of completed runs.
    """
    hall_size = 10 * sqrt(ap_num)
    if user_num is None:
        user_num = int(100 / 4 * ap_num)
    frame_size = 19200
    BW = 20e6
    slot_time = 0.2
    frame_time = frame_size / BW * 1e4
    simulation_time = 2.4 * 200
    site = 'stadium'

    # The task tupple should be aligned carefullty with the unpakcing tupple inside the _single_run function
    # manually because of laziness.
    task = (
        ap_num, main_ap, frame_time, slot_time,
        simulation_time, user_num, hall_size, site, superposition_mode, use_64qam
    )

    keys = [
        'rx_pkt_num_csma', 'collision_pkt_num_csma', 'per_pkt_loss_num_csma',
        'rx_pkt_num_coflood', 'collision_pkt_num_coflood', 'per_pkt_loss_num_coflood', 
        'rx_pkt_num_coflood_per', 'rx_pkt_num_csma_per'
    ]
    totals = {k: 0 for k in keys}
    completed = 0

    futures = []
    try:
        with ProcessPoolExecutor(max_workers=max_workers) as pool:
            for _ in range(iter_num):
                futures.append(pool.submit(_single_run, task))

            with tqdm(total=iter_num, desc="仿真") as pbar:
                for fut in as_completed(futures):
                    res = fut.result()

                    # # sim 输出日志
                    FILTER = 'debuginfo:'
                    if 'log' in res and res['log'].strip():
                        for line in res['log'].splitlines():
                            if line.startswith(FILTER):
                                tqdm.write(line)

                    if 'error' in res:
                        tqdm.write(f"[错误] 子进程异常：{res['error']}")
                        pbar.update(1)
                        continue

                    for k in keys:
                        totals[k] += res[k]
                    snr_last = (res['snr_cdl_coflood'], res['snr_cdl_csma'])
                    completed += 1
                    pbar.update(1)

    except KeyboardInterrupt:
        tqdm.write(f"\n用户中断，已完成 {completed} 个仿真")
        pool.shutdown(wait=False, cancel_futures=True)
        return completed

    if (notation is None):
        if use_64qam:
            if ap_num != len(main_ap):
                notation = f"user_num {user_num} selected {ap_num} AP Optimal Unicast(64QAM CSMA BINDING)&opt-multi-ap(QPSK COFLOOD BINDING)"
            else:
                notation = f"user_num {user_num} random {ap_num} AP Optimal Unicast(64QAM CSMA BINDING)&opt-multi-ap(QPSK COFLOOD BINDING)"
        else:
            notation = ""

    if completed:
        tqdm.write("Statistics: ")
        tqdm.write(f"improve_ratio: {totals['rx_pkt_num_coflood'] / totals['rx_pkt_num_csma']}")
        tqdm.write(f"improve_ratio_per: {totals['rx_pkt_num_coflood_per'] / totals['rx_pkt_num_csma_per']}")
        tqdm.write(f"coflood average throughput: {totals['rx_pkt_num_coflood'] / completed}")
        tqdm.write(f"csma average throughput: {totals['rx_pkt_num_csma'] / completed}")
        tqdm.write(f"per coflood average throughput: {totals['rx_pkt_num_coflood_per'] / completed}")
        tqdm.write(f"per csma average throughput: {totals['rx_pkt_num_csma_per'] / completed}")
        tqdm.write(f'coflood average collision: {totals["collision_pkt_num_coflood"] / completed}')
        tqdm.write(f'csma average collision: {totals["collision_pkt_num_csma"] / completed}\n')
        with open("./result.txt", "a+", encoding="utf-8") as rr:
            rr.write(f"{notation} \n")
            rr.write(datetime.now().isoformat(timespec='seconds') + "\n")
            rr.write(f'itr_num = {iter_num}\n')
            rr.write(f'user_num = {user_num}\n')
            rr.write(f'superposition mode = {res['superposition_mode']}\n')
            rr.write(f'ap num: {ap_num} main_ap: {main_ap}\n')
            rr.write(f'coflood average throughput: {totals["rx_pkt_num_coflood"] / completed}\n')
            rr.write(f'csma average throughput: {totals["rx_pkt_num_csma"] / completed}\n')
            rr.write(f'per coflood average throughput: {totals["rx_pkt_num_coflood_per"] / completed}\n')
            rr.write(f'per csma average throughput: {totals["rx_pkt_num_csma_per"] / completed}\n')
            rr.write(f'coflood average collision: {totals["collision_pkt_num_coflood"] / completed}\n')
            rr.write(f'csma average collision: {totals["collision_pkt_num_csma"] / completed}\n')
            rr.write(f'improve_ratio: {totals["rx_pkt_num_coflood"] / totals["rx_pkt_num_csma"]}\n')
            rr.write(f'improve_ratio_per: {totals["rx_pkt_num_coflood_per"] / totals["rx_pkt_num_csma_per"]}\n')
            rr.write('\n')

    return completed