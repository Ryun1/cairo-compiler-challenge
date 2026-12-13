pub fn join(i: u32) -> u32 {
    let offset = if i < 1000 { i + 1 } else { 2 };
    i + offset
}
