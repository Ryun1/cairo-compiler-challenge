// Deliberately written as consumer code. No compiler intrinsics.
#[feature("byte-span")]
use core::byte_array::ToByteSpanTrait;

#[inline(never)]
pub fn checksum(input: @ByteArray) -> u64 {
    let mut sum = 0_u64;
    for byte in input.span() {
        sum += byte.into();
    };
    sum
}
