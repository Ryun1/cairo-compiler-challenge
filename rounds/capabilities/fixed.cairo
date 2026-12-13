#[starknet::contract]
mod Fixed {
    #[storage]
    struct Storage {}

    #[external(v0)]
    fn hash(self: @ContractState) -> felt252 {
        core::pedersen::pedersen(1, 2)
    }
}
