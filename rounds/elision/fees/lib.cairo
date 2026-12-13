// Fixed-point inputs already occupy a single word. Account balances and
// publicly visible fee quantities retain the wider token representation.
#[starknet::interface]
trait IFeeBook<TState> {
    fn split(self: @TState, gross: u128) -> (u256, u256);
    fn record(ref self: TState, gross: u128);
    fn total(self: @TState) -> u256;
}

#[starknet::contract]
mod FeeBook {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};

    #[storage]
    struct Storage {
        fees: u256,
    }

    #[abi(embed_v0)]
    impl FeeBookImpl of super::IFeeBook<ContractState> {
        fn split(self: @ContractState, gross: u128) -> (u256, u256) {
            let amount: u256 = gross.into();
            (amount / 10000, amount % 10000)
        }

        fn record(ref self: ContractState, gross: u128) {
            let amount: u256 = gross.into();
            self.fees.write(self.fees.read() + amount / 10000);
        }

        fn total(self: @ContractState) -> u256 {
            self.fees.read()
        }
    }
}
