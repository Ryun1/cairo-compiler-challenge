pub fn merge(a:u8,b:u8,flag:bool)->u16{
    let value:felt252=if flag { Into::<u8,felt252>::into(a)*256 } else { Into::<u8,felt252>::into(b)+5 };
    (value+Into::<u8,felt252>::into(a)).try_into().unwrap()
}
