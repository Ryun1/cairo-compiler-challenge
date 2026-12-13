#[starknet::contract]
mod Codec {
    #[storage]
    struct Storage {}

    #[external(v0)]
    fn parts(self: @ContractState, input: u128) -> (u128,u128,u128,u128) {
        let major = input / 10000;
        let minor = input % 10000;
        (major / 100, major % 100, minor / 100, minor % 100)
    }
}
