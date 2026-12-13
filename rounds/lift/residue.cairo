pub fn residue(d:u32, coefficient:u64)->u32 {
    let d: felt252 = (d % 0x2000000).into();
    (d + Into::<u64, felt252>::into(coefficient % 128) * 0x2000000).try_into().unwrap()
}
