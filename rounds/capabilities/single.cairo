#[starknet::contract]
mod Single {
    #[storage]
    struct Storage {}

    #[external(v0)]
    fn offset(self: @ContractState, x: u8) -> u8 {
        if x < 100 { x + 100 } else { 42 }
    }
}
