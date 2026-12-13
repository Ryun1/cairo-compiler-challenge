#[starknet::contract]
mod Table {
    use starknet::storage::{Map, StorageMapReadAccess};

    #[storage]
    struct Storage {
        values: Map<felt252, felt252>,
    }

    #[external(v0)]
    fn read(self: @ContractState, key: felt252) -> felt252 {
        self.values.read(key)
    }
}
