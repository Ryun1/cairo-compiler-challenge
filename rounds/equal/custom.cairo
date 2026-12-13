#[derive(Copy, Drop)]
pub struct V {
    pub tag: u64,
}
impl Distinct of PartialEq<V> {
    fn eq(lhs: @V, rhs: @V) -> bool {
        if *lhs.tag == 7 {
            panic_with_felt252('reached seven');
        }
        lhs.tag != rhs.tag
    }
}
#[inline(never)]
pub fn distinct(x: Span<V>, y: Span<V>) -> bool {
    x == y
}

#[derive(Drop)]
pub struct Packet {
    pub data: u128,
}
impl PacketEq of PartialEq<Packet> {
    fn eq(lhs: @Packet, rhs: @Packet) -> bool {
        (*lhs.data ^ 255) == *rhs.data
    }
    fn ne(lhs: @Packet, rhs: @Packet) -> bool {
        panic_with_felt252('wrong predicate')
    }
}

#[inline(never)]
pub fn masked(left: @Array<Packet>, right: @Array<Packet>) -> bool {
    left == right
}
