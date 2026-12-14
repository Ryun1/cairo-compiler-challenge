// A caller builds returned transfer instructions from immutable payloads.
use starknet::ContractAddress;
use starknet::account::Call;

#[inline(never)]
pub fn route(
    token: ContractAddress, calldata: Span<felt252>, selector: felt252,
) -> Call {
    let data: Array<felt252> = calldata.into();
    Call { to: token, selector, calldata: data.span() }
}

#[inline(never)]
pub fn distribute(
    tokens: Span<ContractAddress>, payload: Span<felt252>, selector: felt252,
) -> Array<Call> {
    let mut out = array![];
    for token in tokens {
        out.append(route(*token, payload, selector));
    }
    out
}

#[inline(never)]
pub fn select(orders: @Array<u256>, index: u32) -> Option<u256> {
    let copy = orders.clone();
    Some(*copy.span().get(index)?.unbox())
}

#[inline(never)]
pub fn rebuild(values: Span<u32>) -> Span<u32> {
    let mut copy = array![];
    for x in values {
        copy.append(*x);
    }
    copy.span()
}

#[inline(never)]
pub fn take_first(values: Span<u32>) -> Option<u32> {
    let mut copy = array![];
    copy.append_span(values);
    let mut data = copy.span();
    Some(*data.pop_front()?)
}

fn send(n: u32, width: u32) {
    let mut args = array![0xaabb];
    let mut tokens = array![];
    for i in 0..n {
        let id: felt252 = (i + 10).into();
        tokens.append(id.try_into().unwrap());
    }
    for i in 0..width {
        args.append(i.into());
    }
    args.append(0xccdd);
    let payload = args.span().slice(1, width);
    let calls = distribute(tokens.span(), payload, selector!("batch"));
    assert!(calls.len() == n);
    if n != 0 {
        let first = *calls.at(0);
        let last = *calls.at(n - 1);
        assert!(first.calldata == payload);
        assert!(last.selector == selector!("batch"));
        assert!(last.to == *tokens.at(n - 1));
        assert!(last.calldata.len() == width);
        if width != 0 {
            assert!(*last.calldata.at(width - 1) == (width - 1).into());
        }
    }
}

#[test]
fn empty() {
    send(0, 0);
    send(1, 0);
}

#[test]
fn one() {
    send(1, 3);
}

#[test]
fn transfer() {
    send(128, 3);
}

#[test]
fn distribution() {
    send(64, 256);
}

#[test]
fn many() {
    send(64, 1024);
}

#[test]
fn lookup() {
    let mut orders = array![];
    for i in 0_u32..1024 {
        orders.append(u256 { low: i.into(), high: 1 });
    }
    for n in 0_u32..32 {
        let index = n * 31;
        assert!(select(@orders, index) == Some(*orders.at(index)));
    }
    assert!(select(@orders, 1024).is_none());
}

#[test]
fn consumer() {
    let mut values = array![];
    for n in 0_u32..1024 {
        values.append(n);
    }
    assert!(take_first(values.span()) == Some(0));
    assert!(rebuild(values.span()) == values.span());
    assert!(take_first(array![].span()).is_none());
    assert!(rebuild(array![].span()).is_empty());
}
