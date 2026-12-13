#[starknet::contract]
mod Directory {
    #[storage]
    struct Storage {}

    #[external(v0)]
    fn same(self: @ContractState, first: Span<felt252>, second: Span<felt252>) -> bool {
        first == second
    }

    #[external(v0)]
    fn records(self: @ContractState, first: Array<u64>, second: Array<u64>) -> bool {
        first == second
    }
}
