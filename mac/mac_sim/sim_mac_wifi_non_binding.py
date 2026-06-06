# -*- coding: utf-8 -*-

""" MAC simulation for dense WiFi deployment
Date: 2023.4.8, 2023.7.16
Author: Wenjun Xie, Lizhao You
reference: High-Rate WiFi Broadcasting in Crowded Scenarios via Lightweight Coordination of Multiple Access Points
"""

from __future__ import division
from __future__ import print_function

from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime
from enum import Enum
import io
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

class MAC_sim_non_binding(MAC_sim_Base):
    def __init__(self, ap_pos, user_pos, frame_time, slot_time,main_ap):
        """ simulate a WiFi system

        :param ap_num: number of AP
        :param ap_pos: ap position
        :param user_pos: user position
        :param frame_time: time length of one frame
        :param superposition_mode: how to counter effect superposition of multiple ap signal on snr.
        """
        # how multiple same signal add up, add all up as default
        self.superposition_mode: SignalSuperpositionMode = SignalSuperpositionMode.ADD
        super().__init__(
            ap_pos=ap_pos,
            user_pos=user_pos,
            frame_time=frame_time,
            slot_time=slot_time,
            superposition_mode=self.superposition_mode,
            per_on=False,
        )

        # carrier sensing diction
        self.tx_cs_dict = dict()

        # data pointer
        self.csma_time_elapsed = 0
        self.coflood_time_elapsed = 0

        # build MAC-Layer CSMA/CA and Coflood Node
        self.csma_user = [CsmaNode('user', self.frame_length_in_slots, mm) for mm in self.mm_user]
        self.csma_ap: list[CsmaNode] = [CsmaNode('ap', self.frame_length_in_slots, mm) for mm in self.mm_ap]
        self.coflood_user = [CofloodNode('user', self.frame_length_in_slots, mm) for mm in self.mm_user]
        self.coflood_ap: list[CofloodNode] = [CofloodNode('ap', self.frame_length_in_slots, mm) for mm in self.mm_ap]
        self.csma_node_state = \
            [[0 for _ in range(self.num_user)], [0 for _ in range(self.num_ap)]]
        self.coflood_node_state = \
            [[0 for _ in range(self.num_user)], [0 for _ in range(self.num_ap)]]

        self.cs_dict = self._get_cs_relationship(self.csma_ap, self.csma_user) # list of users and ap within {_get_cs_relationship::DISTANCE_THRESHOLD}
        self.co_dict=self._get_cs_relationship(self.coflood_ap, self.coflood_user)

        # statistics/buffers are prepared in base class
        self.ap_leader: list[CofloodNode]=[]
        for i in self.coflood_ap:
            if i.mm.dev_id in main_ap: 
                self.ap_leader.append(i)

    def _get_cs_relationship(self, ap_list, user_list):
        """Define binary sensing/communication relationships (non-binding).

        Args:
            ap_list (list): AP nodes.
            user_list (list): User nodes.

        Returns:
            dict: Map of node -> list of in-range nodes.
        """
        DISTANCE_THRESHOLD = 14.5
        # FIXME: to set a correct threshold
        cs_dict = {}  # cs_dict[a] = [...]
        for i in ap_list:
            for j in ap_list:
                if  i!= j:
                    if i.mm.get_distance_from(j.mm) < DISTANCE_THRESHOLD:
                        if i not in cs_dict.keys():
                            cs_dict[i] = [j]
                        else:
                            cs_dict[i].append(j)

        for user in user_list:
            for ap in ap_list:
                #user_id = user.mm.dev_id
                #ap_id = ap.mm.dev_id
                if user.mm.get_distance_from(ap.mm) < DISTANCE_THRESHOLD:
                    if user not in cs_dict.keys():
                        cs_dict[user] = [ap]
                    else:
                        cs_dict[user].append(ap)

        return cs_dict

    def _process_rx_frame_buffer_csma(self, user, rx_slot_sample_buffer, per_on: bool):
        """Process buffered per-slot events into MAC/PER statistics (CSMA, non-binding)."""
        user_rx_slot_samples = rx_slot_sample_buffer[user.mm.dev_id]
        if len(user_rx_slot_samples) == 0:
            return
        # Split into ~4 chunks (each representing one packet)
        chunk_num = int(len(user_rx_slot_samples) / ((self.frame_time / self.slot_time) / 4))
        if chunk_num <= 0:
            chunk_num = 1
        chunk_size = int(len(user_rx_slot_samples) // chunk_num)
        rx_pkt_chunks = [user_rx_slot_samples[i:i + chunk_size] for i in range(0, len(user_rx_slot_samples), chunk_size)]
        for current_chunk in rx_pkt_chunks:
            if len(current_chunk) == 0:
                continue
            has_collision = False
            rx_power_dbm_list = []
            tx_aps = []
            last_tx_ap_count = 0
            for [tx_ap_count, rx_power_dbm_item, ap_rec] in current_chunk:
                if tx_ap_count > 1:
                    print(f'{user.mm.position}')
                    print("collision")
                    self.collision_pkt_num_csma[user.mm.dev_id] += 1
                    has_collision = True
                    break
                last_tx_ap_count = tx_ap_count
                tx_aps = ap_rec
                rx_power_dbm_list.append(rx_power_dbm_item)
            if has_collision:
                continue
            for ap in tx_aps:
                print(f'{ap.mm.dev_id},{ap.mm.position}')
            snr_list = [p_dbm - user.env_noise_dbm for p_dbm in rx_power_dbm_list]
            if len(snr_list) == 0:
                continue
            print('csma')
            print(f"snr {snr_list}")
            print(f'{tx_aps[0].mm.position}' if tx_aps else '')
            print(f'{user.mm.position}')
            successful = True
            last_snr = None
            for s in snr_list:
                self.snr_cdl_csma.append(s)
                last_snr = s
            if per_on:
                per = SnrPerMappingCsma.get_per(last_tx_ap_count or 1, last_snr)
                print(f'csma__ {per}')
                if random.random() < per:
                    successful = False
                    self.per_pkt_loss_num_csma[user.mm.dev_id] += 1
                    print("defeat")
            self.rx_pkt_num_csma[user.mm.dev_id] += 1
            if successful:
                self.rx_pkt_num_csma_per[user.mm.dev_id] += 1
            self.rx_pkt_ap_csma[user.mm.dev_id].append(tx_aps)
            print(f"csma Success {self.rx_pkt_num_csma[user.mm.dev_id]}")

    def _process_rx_frame_buffer_coflood(self, user: CofloodNode, rx_frame_buffer: list, per_on: bool):
        """
        Group all the receive frames (that is not empty) recorded into 4 equal-sized time slots
        and check each slot for collitions, conduct statistics for SNR & MAC_collision,
        then conduct statistics for losses caused by physical layer feature.
        """
        user_rx_frames = rx_frame_buffer[user.mm.dev_id] # all recorded transmissions, including conflicted ones.
        if len(user_rx_frames) == 0:
            return
        
        print('coflood:')
        # Divide the received packets
        time_slot_size = len(user_rx_frames) // 4 
        # Split the list into slots of size 'time_slot_size'; last slot may be shorter
        rx_time_slots = [user_rx_frames[i:i + time_slot_size] for i in range(0, len(user_rx_frames), time_slot_size)]

        # look for conflict in one time slot:
        for rx_time_slot in rx_time_slots:
            # noting happend this slot, skip
            if len(rx_time_slot) == 0:
                continue
            
            has_collision: bool = False
            snr=0
            latest_tx_ap: CofloodNode = None # last ap 
            
            print('coflood:')
            successful_send: bool = True
            for [concurrent_tx_count, rx_power_mw_item, tx_ap] in rx_time_slot:
                if concurrent_tx_count > 1:
                    print(f'collition: {user.mm.position}')
                    self.collision_pkt_num_coflood[user.mm.dev_id] += 1  # 统计因为碰撞 的丢包数
                    has_collision = True
                    break
                latest_tx_ap = tx_ap
                snr = user.pp_model.DbmFrommW(rx_power_mw_item) -user.env_noise_dbm
                self.snr_cdl_coflood.append(snr)
                for ap in tx_ap:
                    print(f'{ap.mm.position}')
                print(f'{user.mm.position}')
                print(f"snr {snr}")

            if not has_collision:
                if per_on is True:
                    success_rate = SnrPerMappingCoflood.get_per(len(latest_tx_ap), snr)
                    if random.random() < success_rate:
                        successful_send = False
                        self.per_pkt_loss_num_coflood[user.mm.dev_id] += 1 # 统计因为物理层PER曲线的丢包数
                self.rx_pkt_num_coflood[user.mm.dev_id] += 1
                if successful_send:
                    self.rx_pkt_num_coflood_per[user.mm.dev_id] += 1
                print(f"coflood Success {self.rx_pkt_num_coflood[user.mm.dev_id]}")

    def _coflood_user_timeslot(self, user, buffer):
        """Record one-slot reception state for a CoFlood user (non-binding)."""
        print(f"user {user.mm.dev_id}")
        [concurrent_tx_count, rx_power_mw_tuple, tx_ap] = user.user_reception_non_binding(self.coflood_ap, self.co_dict)
        (rx_power_sum_mw, rx_power_max_mw, rx_power_max_minus_interf_mw) = rx_power_mw_tuple
        if concurrent_tx_count > 0:
            match self.superposition_mode:
                case SignalSuperpositionMode.ADD:
                    rx_power_mw = rx_power_sum_mw
                case SignalSuperpositionMode.MAX:
                    rx_power_mw = rx_power_max_mw
                case SignalSuperpositionMode.MAX_MINUS_REST:
                    rx_power_mw = rx_power_max_minus_interf_mw
                case _:
                    raise Exception("SignalSuperpositionMode Uninitialized")
            buffer[user.mm.dev_id].append([concurrent_tx_count, rx_power_mw, tx_ap])
        else:
            self._process_rx_frame_buffer_coflood(user, buffer, self.per_on)
            buffer[user.mm.dev_id] = []

    def _csma_user_timeslot(self, user, buffer):
        """Record one-slot reception state for a CSMA user (non-binding)."""
        print(f"user {user.mm.dev_id}")
        [concurrent_tx_count, rx_power_dbm, tx_aps] = user.user_reception_non_binding(self.csma_ap, self.cs_dict)
        if concurrent_tx_count == 0:
            self._process_rx_frame_buffer_csma(user, buffer, self.per_on)
            buffer[user.mm.dev_id] = []
        else:
            buffer[user.mm.dev_id].append([concurrent_tx_count, rx_power_dbm, tx_aps])

def check_loc(x,y,hall_size,edge_size):
    # return (x<edge_size) or (x>hall_size-edge_size) or (y<edge_size) or (y>hall_size-edge_size)
    return (x < edge_size)

# this function work as a debugging friendly replacement, 
# parameters inside are not promised to be exact with _single_run and run1_parallel
def run1(ap_num,main_ap,superposition_mode: SignalSuperpositionMode,iter_num):
    # conference hall
    # hall size increases as the ap num increases, keeping the distance between aps unchanged.
    hall_size = 10 * sqrt(ap_num)
    user_num = 100

    ap_num_per_row = int(sqrt(ap_num))
    gap = hall_size / (ap_num_per_row *2)
    site = 'stadium'
    edge_size=2
    BW = 20e6  # 1Mbps  FIXME(lizhao): should use 6Mbps for BPSK 1/2
    frame_size = 19200 # bits # to make TRIG(sync frame):DATA = 1:50, 
                        # where the slot_length of one sync frame is one slot,
                        # which is currnetly included in the implementation of the
                        # state machine function of each (more specifically two) device model(s).
    slot_time = 0.2  # 0.2ms
    frame_time = frame_size / BW * 10e3  # ms # 1个frame传输时间9.6（frame_time）,1个frame 48 slot
    simulation_time = 2.4 * 200 * 1 # ms 50 frames * N
    csma_count=0
    csma_col=0
    coflood_col=0
    csma_per = 0
    coflood_per = 0
    coflood_count=0
    coflood_count_per=0
    csma_count_per = 0

    # iter_num = 100 # TODO:
    for i in range(iter_num):
        ap_pos = []
        user_pos = []
        if site=='Football Field':
            user_count=0
            while user_count<user_num:
                x = np.random.uniform(low=0.0, high=hall_size, size=(1,))
                y = np.random.uniform(low=0.0, high=hall_size, size=(1,))
                if check_loc(x[0],y[0],hall_size,edge_size):
                    user_pos.append([x[0],y[0]])
                    user_count=user_count+1
            ap_count=0
            x = np.linspace(start=gap, stop=hall_size - gap, num=ap_num_per_row)
            y = np.linspace(start=gap, stop=hall_size - gap, num=ap_num_per_row)
            for i in range(len(x)):
                for j in range(len(y)):
                    if check_loc(x[i],y[j],hall_size,edge_size):
                        ap_pos.append([x[i], y[j]])
                        ap_count+=1
            ap_num=ap_count
        elif site=='stadium':
            import numpy as np
            x = np.linspace(start=gap, stop=hall_size - gap, num=ap_num_per_row)
            y = np.linspace(start=gap, stop=hall_size - gap, num=ap_num_per_row)
            for i in range(len(x)):
                for j in range(len(y)):
                    ap_pos.append([x[i], y[j]])

            # users: randomly distributed
            # np.random.seed(1515)
            x = np.random.uniform(low=0.0, high=hall_size, size=(user_num,))
            y = np.random.uniform(low=0.0, high=hall_size, size=(user_num,))
            user_pos = [(x[i], y[i]) for i in range(user_num)]
            # user_pos = [(13, 13) for i in range(user_num)]


        sim = MAC_sim_non_binding(ap_pos, user_pos, frame_time, slot_time,main_ap)
        sim.superposition_mode = superposition_mode;
        sim.run(0, simulation_time)
        tqdm.write(f"csma throughout {sum(sim.rx_pkt_num_csma)}")
        tqdm.write(f"coflood throughout {sum(sim.rx_pkt_num_coflood)}")
        tqdm.write(f"csma throughout per {sum(sim.rx_pkt_num_csma_per)}")
        tqdm.write(f"coflood throughout per {sum(sim.rx_pkt_num_coflood_per)}")
        # print(sim.succ_num)
        csma_count+=sum(sim.rx_pkt_num_csma)
        csma_col+=sum(sim.collision_pkt_num_csma)
        csma_per += sum(sim.per_pkt_loss_num_csma)
        coflood_count+=sum(sim.rx_pkt_num_coflood)
        coflood_col+=sum(sim.collision_pkt_num_coflood)
        coflood_per += sum(sim.per_pkt_loss_num_coflood)
        coflood_count_per += sum(sim.rx_pkt_num_coflood_per)
        csma_count_per += sum(sim.rx_pkt_num_csma_per)

        import numpy as np
        import matplotlib.pyplot as plt

        sorted_data_coflood = np.sort(sim.snr_cdl_coflood)
        tqdm.write(f"{sorted_data_coflood}")
        yvals_coflood = np.arange(len(sorted_data_coflood)) / float(len(sorted_data_coflood) - 1)  # 计算对应的CDF值
        plt.plot(sorted_data_coflood, yvals_coflood,label='coflood_snr')
        sorted_data_csma = np.sort(sim.snr_cdl_csma)
        yvals_csma = np.arange(len(sorted_data_csma)) / float(len(sorted_data_csma) - 1)  # 计算对应的CDF值
        plt.plot(sorted_data_csma, yvals_csma,label='csma_snr')
        plt.legend(loc='upper right')
        plt.xlabel('Value ')
        plt.ylabel('cumulative Probability ')
        plt.title('CDF curve ')
        plt.grid(True)
        plt.savefig('cdl')

    tqdm.write(f"improve_ratio: {coflood_count / csma_count}")
    tqdm.write(f"improve_ratio_per: {coflood_count_per / csma_count_per}")
    tqdm.write(f"coflood average throughout: {coflood_count / iter_num}")
    tqdm.write(f"csma average throughout: {csma_count / iter_num}")
    tqdm.write(f"per coflood average throughout: {coflood_count_per / iter_num}")
    tqdm.write(f"per csma average throughout: {csma_count_per / iter_num}")

    tqdm.write(f"collsion csma: {csma_col / iter_num}")
    tqdm.write(f"collsion coflood: {coflood_col / iter_num}")
    tqdm.write(f"collsion csma per: {csma_per / iter_num}")
    tqdm.write(f"collsion coflood per: {coflood_per / iter_num}")
    tqdm.write(f"coflood average throughout: {coflood_count / iter_num}")
    tqdm.write(f"csma average throughout: {csma_count / iter_num}")
    tqdm.write(f"per coflood average throughout: {coflood_count_per / iter_num}")
    tqdm.write(f"per csma average throughout: {csma_count_per / iter_num}")
    with open("../result.txt","a+") as rr:
        rr.write(datetime.now().isoformat(timespec='seconds'))
        rr.write('itr_num = {}\n'.format(iter_num))
        rr.write('superposition_mode = {}\n'.format(sim.superposition_mode))
        rr.write('ap num:{} main_ap:{} \n'.format(ap_num,main_ap))
        rr.write('coflood average throughout:{} \n'.format(coflood_count / iter_num))
        rr.write('csma average throughout:{} \n'.format(csma_count / iter_num))
        rr.write('per coflood average throughout:{} \n'.format(coflood_count_per / iter_num))
        rr.write('per csma average throughout:{} \n'.format(csma_count_per / iter_num))
        rr.write('improve_ratio:{} \n'.format(coflood_count/csma_count))
        rr.write('improve_ratio_per:{} \n'.format(coflood_count_per / csma_count_per))
        rr.write('\n')

# 并行
def _single_run(args):
    log_buf = io.StringIO()

    try:
        with redirect_stdout(log_buf), redirect_stderr(log_buf):
            # 所有 print 和 tqdm.write 都会被捕获进 log_buf
            (ap_num, main_ap, frame_time, slot_time, 
             simulation_time, user_num, hall_size, superposition_mode) = args

            ap_num_per_row = int(sqrt(ap_num))
            gap = hall_size / (ap_num_per_row * 2)

            x = np.linspace(gap, hall_size - gap, ap_num_per_row)
            y = np.linspace(gap, hall_size - gap, ap_num_per_row)
            ap_pos = [(xi, yj) for xi in x for yj in y]

            ux = np.random.uniform(0, hall_size, user_num)
            uy = np.random.uniform(0, hall_size, user_num)
            user_pos = list(zip(ux, uy))

            # run
            sim = MAC_sim_non_binding(ap_pos, user_pos,
                          frame_time, slot_time, main_ap)
            sim.superposition_mode = superposition_mode
            sim.run(0, simulation_time)

            return {
                'csma_count':         sum(sim.rx_pkt_num_csma),
                'csma_col':           sum(sim.collision_pkt_num_csma),
                'csma_per':           sum(sim.per_pkt_loss_num_csma),
                'coflood_count':      sum(sim.rx_pkt_num_coflood),
                'coflood_col':        sum(sim.collision_pkt_num_coflood),
                'coflood_per':        sum(sim.per_pkt_loss_num_coflood),
                'coflood_count_per':  sum(sim.rx_pkt_num_coflood_per),
                'csma_count_per':     sum(sim.rx_pkt_num_csma_per),
                'snr_coflood':        sim.snr_cdl_coflood,
                'snr_csma':           sim.snr_cdl_csma,
                'superposition_mode': sim.superposition_mode,
                'log':                log_buf.getvalue(),
            }

    except Exception as e:
        import traceback
        traceback_txt = traceback.format_exc()
        return {
            'error': f"{traceback_txt}\n{str(e)}",
            'log': log_buf.getvalue(),
        }
def run1_parallel(ap_num, main_ap, superposition_mode: SignalSuperpositionMode, iter_num, max_workers=30, user_num = None, notation = None): # worker数量照可用线程
    # 串行代码抄下来的
    hall_size = 10 * sqrt(ap_num)
    if user_num is None:
        user_num = int(100 / 4 * ap_num)
    frame_size = 19200
    BW = 20e6
    slot_time = 0.2
    frame_time = frame_size / BW * 1e4
    simulation_time = 2.4 * 200

    # The task tupple should be aligned carefullty with the unpakcing tupple inside the _single_run function
    # manually because of laziness.
    task = (ap_num, main_ap, frame_time, slot_time,
            simulation_time, user_num, hall_size, superposition_mode) 
    # Keys for accessing statistic data in totals in the parallel management part.
    keys = ['csma_count', 'csma_col', 'csma_per',
            'coflood_count', 'coflood_col', 'coflood_per',
            'coflood_count_per', 'csma_count_per']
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
                        completed += 1
                        pbar.update(1)
                        continue

                    for k in keys:
                        totals[k] += res[k]
                    snr_last = (res['snr_coflood'], res['snr_csma'])
                    completed += 1
                    pbar.update(1)

    except KeyboardInterrupt:
        tqdm.write(f"\n用户中断，已完成 {completed} 个仿真")
        pool.shutdown(wait=False, cancel_futures=True)
        return completed
    
    if (notation is None):
        if ap_num != len(main_ap):
            notation = f"user_num {user_num} selected {ap_num} AP Uncooperative Broadcast(QPSK CSMA NONBINDING)&Cooperative Broadcast(QPSK coflood NONBINDING)"
        else:
            notation = f"user_num {user_num} random {ap_num} AP Uncooperative Broadcast(QPSK CSMA NONBINDING)&Cooperative Broadcast(QPSK coflood NONBINDING)"
            
    if completed:
        tqdm.write("NON-BINDING Statistics:")
        tqdm.write(f"improve_ratio: {totals['coflood_count'] / totals['csma_count']}")
        tqdm.write(f"improve_ratio_per: {totals['coflood_count_per'] / totals['csma_count_per']}")
        tqdm.write(f"coflood average throughput: {totals['coflood_count'] / completed}")
        tqdm.write(f"csma average throughput: {totals['csma_count'] / completed}")
        tqdm.write(f"per coflood average throughput: {totals['coflood_count_per'] / completed}")
        tqdm.write(f"per csma average throughput: {totals['csma_count_per'] / completed}\n")
        with open("./result.txt", "a+", encoding="utf-8") as rr:
            rr.write(f"{notation} \n")
            rr.write(datetime.now().isoformat(timespec='seconds') + "\n")
            rr.write(f'itr_num = {iter_num}\n')
            rr.write(f'user_num = {user_num}\n')
            rr.write(f'superposition mode = {res['superposition_mode']}\n')
            rr.write(f'ap num: {ap_num} main_ap: {main_ap}\n')
            rr.write(f'coflood average throughput: {totals["coflood_count"] / completed}\n')
            rr.write(f'csma average throughput: {totals["csma_count"] / completed}\n')
            rr.write(f'per coflood average throughput: {totals["coflood_count_per"] / completed}\n')
            rr.write(f'per csma average throughput: {totals["csma_count_per"] / completed}\n')
            rr.write(f"mac collsion coflood: {totals['coflood_col'] / iter_num}\n")
            rr.write(f"mac collsion csma: {totals['csma_col'] / iter_num}\n")
            rr.write(f'improve_ratio: {totals["coflood_count"] / totals["csma_count"]}\n')
            rr.write(f'improve_ratio_per: {totals["coflood_count_per"] / totals["csma_count_per"]}\n')
            rr.write('\n')

    return completed