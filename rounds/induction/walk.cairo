pub fn walk(mut i: u32, mut acc: u32) -> u32 {
    while i < 1000 {
        acc += i * 2;
        i += 1;
    };
    acc
}
