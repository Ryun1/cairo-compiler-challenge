#[inline(never)]
pub fn same(left: Span<u64>, right: Span<u64>) -> bool {
    left == right
}
#[inline(never)]
pub fn felt(left: Span<felt252>, right: Span<felt252>) -> bool {
    left == right
}
#[inline(never)]
pub fn words(left: Span<bytes31>, right: Span<bytes31>) -> bool {
    left == right
}
#[inline(never)]
pub fn bytes(left: Span<u8>, right: Span<u8>) -> bool {
    left == right
}
