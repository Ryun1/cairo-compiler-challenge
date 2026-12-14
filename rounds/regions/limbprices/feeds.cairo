// Isolated staking oracle. Seed all three storage fields and deploy
// the dependency before measuring the unmodified yearly_mint ABI.
use starknet::SyscallResultTrait;
use starknet::syscalls::{deploy_syscall, storage_write_syscall};

pub fn prepare_curve(stake: u128, supply: u128, rate: u16) {
    let class = 1.try_into().unwrap();
    let data = array![stake.into()];
    let (feed, _) = deploy_syscall(class, 0, data.span(), false).unwrap_syscall();
    let staking = selector!("staking_dispatcher").try_into().unwrap();
    let total = selector!("total_supply").try_into().unwrap();
    let coefficient = selector!("c_num").try_into().unwrap();
    storage_write_syscall(0, staking, feed.into()).unwrap_syscall();
    storage_write_syscall(0, total, supply.into()).unwrap_syscall();
    storage_write_syscall(0, coefficient, rate.into()).unwrap_syscall();
}

#[starknet::contract]
pub mod Reads {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};

    #[storage]
    struct Storage {
        stake: u128,
    }

    #[constructor]
    fn constructor(ref self: ContractState, stake: u128) {
        self.stake.write(stake);
    }

    #[external(v0)]
    fn get_current_total_staking_power(self: @ContractState) -> (u128, u128) {
        (self.stake.read(), 0)
    }
}
