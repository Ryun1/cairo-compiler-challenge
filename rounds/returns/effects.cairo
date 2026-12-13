pub fn effects(a: u8, b: u16, ref log: Array<felt252>) -> u32 {
    let x = written(a,b,ref log);
    log.append(x);
    x.try_into().unwrap()
}

#[inline(never)]
fn written(a: u8, b: u16, ref log: Array<felt252>) -> felt252 {
    log.append(a.into());
    log.append(b.into());
    Into::<u16,felt252>::into(b)*256+Into::<u8,felt252>::into(a)
}
