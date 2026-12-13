#[starknet::contract]
mod Plain {
    #[storage]
    struct Storage {}

    #[external(v0)]
    fn add(self: @ContractState, x: felt252, y: felt252) -> felt252 {
        x + y
    }
}
