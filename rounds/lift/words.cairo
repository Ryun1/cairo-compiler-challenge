pub fn words(a:u32,b:u32,c:u32,d:u32) -> u128 {
    let low: felt252 = Into::<u32, felt252>::into(a)
        + 0x100000000
            * (Into::<u32, felt252>::into(b)
                + 0x100000000
                    * (Into::<u32, felt252>::into(c)
                        + 0x100000000 * Into::<u32, felt252>::into(d)));
    low.try_into().unwrap()
}
