// Companion crate only. Each read dispatches through the ordinary
// contract syscall mechanism to a separately deployed local fixture.
use starknet::SyscallResultTrait;
use starknet::syscalls::{deploy_syscall, storage_write_syscall};

pub fn prepare_rewards(yearly_mint: u128, seconds: u32) {
    let class = 1.try_into().unwrap();
    let data = array![yearly_mint.into(), seconds.into()];
    let (feed, _) = deploy_syscall(class, 0, data.span(), false).unwrap_syscall();
    let curve = selector!("minting_curve_dispatcher").try_into().unwrap();
    let staking = selector!("staking_contract").try_into().unwrap();
    storage_write_syscall(0, curve, feed.into()).unwrap_syscall();
    storage_write_syscall(0, staking, feed.into()).unwrap_syscall();
}

#[starknet::contract]
pub mod Reads {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};

    #[storage]
    struct Storage {
        mint: u128,
        duration: u32,
    }

    #[constructor]
    fn constructor(ref self: ContractState, mint: u128, duration: u32) {
        self.mint.write(mint);
        self.duration.write(duration);
    }

    #[external(v0)]
    fn yearly_mint(self: @ContractState) -> u128 {
        self.mint.read()
    }

    #[external(v0)]
    fn get_epoch_info(self: @ContractState) -> (u32, u32, u64, u64, u32, u32) {
        // Current duration, length, starting block and epoch,
        // previous length and duration. The simulated block is 0.
        (self.duration.read(), 1, 0, 1, 0, 0)
    }
}
