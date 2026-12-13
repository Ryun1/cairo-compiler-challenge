pub fn reverse(mut i: u32, mut acc: u32) -> u32 {
    while 1000 < i {
        acc += i;
        i -= 1;
    };
    acc
}
