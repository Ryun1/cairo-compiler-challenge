#[starknet::interface]
trait IProbe<T> {
    fn probe(self: @T) -> u128;
}

#[starknet::contract]
mod probe {
    #[storage]
    struct Storage {}

    #[abi(embed_v0)]
    impl Probe of super::IProbe<ContractState> {
        fn probe(self: @ContractState) -> u128 {
            core::testing::get_available_gas()
        }
    }
}
