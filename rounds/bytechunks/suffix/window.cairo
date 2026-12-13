#[starknet::contract]
mod Window {
    #[feature("byte-span")]
    use core::byte_array::{ByteSpanTrait, ToByteSpanTrait};

    #[storage]
    struct Storage {}

    #[external(v0)]
    fn equal(
        self: @ContractState,
        left: ByteArray,
        right: ByteArray,
        start: u32,
        stop: u32,
        other_start: u32,
        other_stop: u32,
    ) -> Option<bool> {
        let x = left.span().get(start..stop)?;
        let y = right.span().get(other_start..other_stop)?;
        Some(x == y)
    }
}
