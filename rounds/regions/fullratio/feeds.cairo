// Separate setup contract initializes a local pool storage image before
// each measured call. The measured Pool wrapper comes from the pinned project.
#[starknet::contract]
pub mod Seed {
    use starknet::storage::{
        Map, MutableVecTrait, StorageMapWriteAccess, StoragePathEntry, StoragePointerWriteAccess, Vec,
    };
    use starknet::{ContractAddress, SyscallResultTrait};
    use starknet::syscalls::deploy_syscall;

    #[derive(Copy, Drop, starknet::Store)]
    struct MemberV1 {
        version: u8,
        reward_address: ContractAddress,
        old_balance: u128,
        old_index: u128,
        old_unclaimed: u128,
        old_commission: u16,
        unpool_amount: u128,
        unpool_time: Option<u64>,
        entry: u64,
        checkpoint: (u64, u128, u64),
    }

    #[starknet::storage_node]
    struct Balances {
        checkpoints: Vec<(u64, u128, u64)>,
    }

    #[starknet::storage_node]
    struct Index {
        checkpoints: Vec<(u64, u128)>,
    }

    #[storage]
    struct Storage {
        pool_member_info: Map<ContractAddress, MemberV1>,
        pool_member_epoch_balance: Map<ContractAddress, Balances>,
        staking_pool_dispatcher: ContractAddress,
        staker_address: ContractAddress,
        staking_rewards_base_value: u128,
        cumulative_rewards_trace: Index,
    }

    #[external(v0)]
    fn prepare(ref self: ContractState, n: u64, amount: u128, delta: u128, base: u128) {
        let member: ContractAddress = 7.try_into().unwrap();
        let class = 1.try_into().unwrap();
        let data = array![(n + 2).into()];
        let (feed, _) = deploy_syscall(class, 0, data.span(), false).unwrap_syscall();
        self.staking_pool_dispatcher.write(feed);
        self.staker_address.write(42.try_into().unwrap());
        self.staking_rewards_base_value.write(base);
        self.pool_member_info.write(member, MemberV1 {
            version: 2, reward_address: 23.try_into().unwrap(), old_balance: amount,
            old_index: 0, old_unclaimed: 0, old_commission: 0, unpool_amount: 0,
            unpool_time: None, entry: 0, checkpoint: (1, amount, 0),
        });
        self.cumulative_rewards_trace.checkpoints.push((0, 0));
        self.cumulative_rewards_trace.checkpoints.push((1, delta));
        for i in 0..n {
            let epoch = i + 2;
            self.pool_member_epoch_balance.entry(member).checkpoints
                .push((epoch, amount + (i + 1).into(), epoch));
            self.cumulative_rewards_trace.checkpoints.push((epoch, delta * epoch.into()));
        }
    }
}

// Local oracle only supplies the two external interfaces used by the query.
#[starknet::contract]
pub mod Reads {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};

    #[storage]
    struct Storage {
        epoch: u64,
    }

    #[constructor]
    fn constructor(ref self: ContractState, epoch: u64) {
        self.epoch.write(epoch);
    }

    #[external(v0)]
    fn get_current_epoch(self: @ContractState) -> u64 {
        self.epoch.read()
    }

    #[external(v0)]
    fn staker_pool_info(self: @ContractState, staker_address: felt252) -> (Option<u16>, u32) {
        assert(staker_address == 42, 'staker');
        (Some(173), 0)
    }
}
