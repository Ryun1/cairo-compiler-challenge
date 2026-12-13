pub fn pair(a:u64, b:u64)->u128 {
    (Into::<u64,felt252>::into(a) + Into::<u64,felt252>::into(b)*0x10000000000000000).try_into().unwrap()
}
