// A separate local contract supplies simulated checkpoint state. Its
// only entry point runs before the measured production wrapper.
#[starknet::contract]
pub mod Ledger {
    use starknet::ContractAddress;
    use starknet::storage::{
        Map, MutableVecTrait, StorageMapWriteAccess, StoragePathEntry,
        StoragePointerWriteAccess, Vec,
    };
    use starkware_utils::storage::iterable_map::{IterableMap, IterableMapWriteAccessImpl};
    use starkware_utils::trace::trace::{MutableTraceTrait, Trace};

    #[starknet::storage_node]
    struct Pools {
        pools: IterableMap<ContractAddress, ContractAddress>,
    }

    #[storage]
    struct Storage {
        epoch_info: (u32, u32, u64, u64, u32, u32),
        tokens_total_stake_trace: Map<ContractAddress, Trace>,
        staker_own_balance_trace: Map<ContractAddress, Trace>,
        staker_delegated_balance_trace: Map<ContractAddress, Map<ContractAddress, Trace>>,
        staker_pool_info: Map<ContractAddress, Pools>,
        btc_tokens: IterableMap<ContractAddress, (u64, bool)>,
        stakers: Vec<ContractAddress>,
        staker_info: Map<ContractAddress, u8>,
    }

    #[external(v0)]
    fn seed(ref self: ContractState, total: u128, btc: u128, entries: Span<(u128, u128, bool)>) {
        let strk = 0x04718f5a0fc34cc1af16a1cdee98ffb20c31f5cd61d6ab07201858f4287c938d
            .try_into().unwrap();
        let token: ContractAddress = 9999.try_into().unwrap();
        self.epoch_info.write((3600, 10, 0, 0, 0, 0));
        self.tokens_total_stake_trace.entry(strk).insert(0, total);
        if btc != 0 {
            self.btc_tokens.write(token, (0, true));
            self.tokens_total_stake_trace.entry(token).insert(0, btc);
        }
        let mut i: felt252 = 0;
        for row in entries {
            let (amount, delegated, active) = *row;
            i += 1;
            let address: ContractAddress = i.try_into().unwrap();
            self.stakers.push(address);
            if active {
                // VInternalStakerInfo::V1, with no unstake time.
                // All remaining slots and optional keys default to zero.
                self.staker_info.write(address, 2);
            }
            self.staker_own_balance_trace.entry(address).insert(0, amount);
            if delegated != 0 {
                let pool: ContractAddress = (1000 + i).try_into().unwrap();
                self.staker_pool_info.entry(address).pools.write(pool, token);
                self.staker_delegated_balance_trace.entry(address).entry(pool).insert(0, delegated);
            }
        }
    }
}
