#[feature("byte-span")]
use core::byte_array::{ByteSpan, ByteSpanIter, ByteSpanTrait, ToByteSpanTrait};

#[inline(never)]
pub fn read_all(data: ByteSpan) -> Array<u8> {
    let mut bytes = array![];
    for byte in data {
        bytes.append(byte);
    };
    bytes
}

#[inline(never)]
pub fn view(data: @ByteArray) -> ByteSpanIter {
    data.span().into_iter()
}

#[inline(never)]
pub fn fresh(data: @ByteArray) -> Option<u8> {
    let mut it = view(data);
    it.next()
}

#[inline(never)]
pub fn score(data: @ByteArray) -> u64 {
    let mut sum = 0_u64;
    for byte in data.span() {
        sum += byte.into();
    };
    sum
}

#[inline(never)]
pub fn same(first: ByteSpan, second: ByteSpan) -> bool {
    first == second
}
