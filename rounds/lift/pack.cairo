pub fn pack(a:u32, b:u32)->u64 {
    (Into::<u32,felt252>::into(a) + Into::<u32,felt252>::into(b)*0x100000000).try_into().unwrap()
}
