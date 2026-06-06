from mac_sim.sim_mac_wifi import run1_parallel, SignalSuperpositionMode
from mac_sim import sim_mac_wifi_non_binding as non_binding


if __name__ == "__main__": # windows want this for multi-processing
    iter_num=1
    
# spectral efficiency
    # ap_num = 36
    # run1_parallel(ap_num, range(ap_num), SignalSuperpositionMode.MAX, iter_num, user_num=50, use_64qam=True)
    # non_binding.run1_parallel(4, range(4), non_binding.SignalSuperpositionMode.ADD, iter_num, user_num=50)
    
    # run1_parallel(ap_num, range(ap_num), SignalSuperpositionMode.MAX, iter_num, user_num=100, use_64qam=True)
    # non_binding.run1_parallel(4, range(4), non_binding.SignalSuperpositionMode.ADD, iter_num, user_num=100)
    
    # run1_parallel(ap_num, range(ap_num), SignalSuperpositionMode.MAX, iter_num, user_num=200, use_64qam=True)
    # non_binding.run1_parallel(4, range(4), non_binding.SignalSuperpositionMode.ADD, iter_num, user_num=200)
    
    # run1_parallel(ap_num, range(ap_num), SignalSuperpositionMode.MAX, iter_num, user_num=300, use_64qam=True)
    # non_binding.run1_parallel(4, range(4), non_binding.SignalSuperpositionMode.ADD, iter_num, user_num=300)
    
    # run1_parallel(ap_num, range(ap_num), SignalSuperpositionMode.MAX, iter_num, user_num=400, use_64qam=True)
    # non_binding.run1_parallel(4, range(4), non_binding.SignalSuperpositionMode.ADD, iter_num, user_num=400)
    
    # run1_parallel(ap_num, range(ap_num), SignalSuperpositionMode.MAX, iter_num, user_num=500, use_64qam=True)
    # non_binding.run1_parallel(4, range(4), non_binding.SignalSuperpositionMode.ADD, iter_num, user_num=500)
    
    user_num = 100
    random = True
    run1_parallel(4, range(4) if random else [0], SignalSuperpositionMode.MAX, iter_num, user_num=user_num, use_64qam=True)
    non_binding.run1_parallel(4, range(4) if random else [0], non_binding.SignalSuperpositionMode.ADD, iter_num, user_num=user_num)

# 4AP supportted throughput
    # user_num_list=[100, 500]
    # randoms = [False, True]
    # for random in randoms:
    #     for user_num in user_num_list:
    #         # 4 AP
    #             # Optimal Unicast(64QAM  BINDING)
    #             # opt-multi-ap(QPSK COFLOOD BINDING)
    #         run1_parallel(4, range(4) if random else [0], SignalSuperpositionMode.MAX, iter_num, user_num=user_num, use_64qam=True)
    #             # Uncooperative Broadcast(QPSK  NONBINDING)
    #             # Cooperative Broadcast(QPSK coflood NONBINDING) 
    #         non_binding.run1_parallel(4, range(4) if random else [0], non_binding.SignalSuperpositionMode.ADD, iter_num, user_num=user_num)
    #         # 9 AP
    #             # Optimal Unicast(64QAM  BINDING)
    #             # opt-multi-ap(QPSK COFLOOD BINDING)
    #         run1_parallel(9, range(9) if random else [4], SignalSuperpositionMode.MAX, iter_num, user_num=user_num, use_64qam=True)
    #             # Uncooperative Broadcast(QPSK  NONBINDING)
    #             # Cooperative Broadcast(QPSK coflood NONBINDING) 
    #         non_binding.run1_parallel(9, range(9) if random else [4],  non_binding.SignalSuperpositionMode.ADD, iter_num, user_num=user_num)
    #         # 16 AP
    #             # Optimal Unicast(64QAM  BINDING)
    #             # opt-multi-ap(QPSK COFLOOD BINDING)
    #         run1_parallel(16, range(16) if random else [0,3,12,15], SignalSuperpositionMode.MAX, iter_num, user_num=user_num, use_64qam=True)
    #             # Uncooperative Broadcast(QPSK  NONBINDING)
    #             # Cooperative Broadcast(QPSK coflood NONBINDING) 
    #         non_binding.run1_parallel(16, range(16) if random else [0,3,12,15],  non_binding.SignalSuperpositionMode.ADD, iter_num, user_num=user_num)
    #         # 25 AP
    #             # Optimal Unicast(64QAM  BINDING)
    #             # opt-multi-ap(QPSK COFLOOD BINDING)
    #         run1_parallel(25, range(25) if random else [0,4,12,20,24], SignalSuperpositionMode.MAX, iter_num, user_num=user_num, use_64qam=True)
    #             # Uncooperative Broadcast(QPSK  NONBINDING)
    #             # Cooperative Broadcast(QPSK coflood NONBINDING) 
    #         non_binding.run1_parallel(25, range(25) if random else [0,4,12,20,24],  non_binding.SignalSuperpositionMode.ADD, iter_num, user_num=user_num)
    #         # 36 AP
    #             # Optimal Unicast(64QAM  BINDING)
    #             # opt-multi-ap(QPSK COFLOOD BINDING)
    #         run1_parallel(36, range(36) if random else [7,10,25,28], SignalSuperpositionMode.MAX, iter_num, user_num=user_num, use_64qam=True)
    #             # Uncooperative Broadcast(QPSK  NONBINDING)
    #             # Cooperative Broadcast(QPSK coflood NONBINDING) 
    #         non_binding.run1_parallel(36, range(36) if random else [7,10,25,28],  non_binding.SignalSuperpositionMode.ADD, iter_num, user_num=user_num)