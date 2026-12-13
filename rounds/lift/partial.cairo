pub fn partial(a:u32,b:u32)->Option<u32>{
    (Into::<u32,felt252>::into(a)+Into::<u32,felt252>::into(b)*17).try_into()
}
