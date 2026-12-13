pub fn quotient(x: u32) -> u32 {
    let d: NonZero<u32> = 10;
    let n: u32 = d.into();
    let digit: u8 = (x % n).try_into().unwrap();
    let result: u8 = digit + 48;
    result.into()
}
