#[starknet::contract]
mod Packet {
    #[feature("byte-span")]
    use core::byte_array::ToByteSpanTrait;

    #[storage]
    struct Storage {}

    #[external(v0)]
    fn inspect(self: @ContractState, data: ByteArray) -> (u64, ByteArray) {
        let mut total = 0_u64;
        for byte in data.span() {
            total += byte.into();
        };
        (total, data)
    }

    #[external(v0)]
    fn same(self: @ContractState, left: ByteArray, right: ByteArray) -> bool {
        left.span() == right.span()
    }
}
