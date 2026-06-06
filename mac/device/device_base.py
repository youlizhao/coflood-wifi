# -*- coding: utf-8 -*-

from __future__ import annotations

from typing import Self

from models.propagation_model import FriisPropagationLossModel
from models.mobility_model import MobilityModel

# 802.11p
CW0 = 16
CWmax = 1024

class NodeStatus:
    IDLE = 0
    SEND = 1
    RECEIVE = 2

class MACDeviceBase(object):
    def __init__(self, node_type: str, frame_length_in_slots: int, mm: MobilityModel):
        # TODO: separate PHY parameters from MAC-Layer part
        assert (node_type == 'ap' or node_type == 'user')
        self.node_type = node_type

        # PHY-Layer parameters
        self.mm = mm
        self.pp_model = FriisPropagationLossModel()
        self.state = NodeStatus.IDLE
        self.env_noise_dbm = -80

        # MAC-Layer parameters
        self.CW = CW0
        self.backoff_timer = -1
        self.frame_length_in_slots = frame_length_in_slots
        self.transmission_timer = -1

        # AP binding related properties
        self.user_bind_list: list[Self] = []
        self.user_bind_list_iterate_index = 0
        self.bindded_ap: Self | None = None

    def register_user(self, user: Self) -> None:
        self.user_bind_list.append(user)

    def _iterate_user_bind_list(self) -> Self | None:
        if len(self.user_bind_list) == 0:
            self.user_bind_list_iterate_index = 0
            return None
        self.user_bind_list_iterate_index += 1
        if self.user_bind_list_iterate_index == len(self.user_bind_list):
            self.user_bind_list_iterate_index = 0
        return self.user_bind_list[self.user_bind_list_iterate_index]
