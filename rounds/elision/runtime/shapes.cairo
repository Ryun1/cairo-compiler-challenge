pub fn rate(x:u128,y:u128) -> u256 {
    let a:u256 = x.into();
    let b:u256 = y.into();
    a / b
}

pub fn both(x:u128,y:u128) -> (u256,u256) {
    let a:u256 = x.into();
    let b:u256 = y.into();
    (a / b, a % b)
}

pub fn wide(x:u128,y:u128) -> u256 {
    let a = u256 { low:x, high:1 };
    let b:u256 = y.into();
    a / b
}
