use starknet::ContractAddress;
use starknet::account::Call;

// Calldata is the standard transfer pair (recipient, u256 amount).
#[derive(Copy, Drop, Serde)]
pub struct Transfer {
    recipient: ContractAddress,
    amount: u256,
}

// A wallet policy can also receive arbitrary externally provided Calls.
// Only a local caller that built this exact calldata has a typed witness.
#[inline(always)]
fn permitted(call: Call, denied: ContractAddress) -> bool {
    if call.selector != selector!("transfer") { return false; }
    let mut raw = call.calldata;
    let Some(row): Option<Transfer> = Serde::deserialize(ref raw) else { return false; };
    raw.is_empty() && row.recipient != denied && row.amount.high == 0
}

#[inline(never)]
pub fn inspect(call: Call, denied: ContractAddress) -> bool {
    permitted(call, denied)
}

#[inline(never)]
pub fn build(
    token: ContractAddress, entries: Span<Transfer>, denied: ContractAddress,
) -> Option<Array<Call>> {
    let mut calls = array![];
    for row in entries {
        // Encode a length-prefixed transfer followed by a routing word.
        let mut data = array![3];
        row.serialize(ref data);
        data.append(token.into());
        let mut packet = data.span();
        let calldata: Span<felt252> = Serde::deserialize(ref packet)?;
        let route: ContractAddress = Serde::deserialize(ref packet)?;
        let call = Call { to: route, selector: selector!("transfer"), calldata };
        if !permitted(call, denied) { return None; }
        calls.append(call);
    }
    Some(calls)
}

fn run(n: u32) {
    let token: ContractAddress = 200.try_into().unwrap();
    let denied: ContractAddress = 42.try_into().unwrap();
    let recipient: ContractAddress = 123.try_into().unwrap();
    let mut input = array![];
    for i in 0..n {
        input.append(Transfer { recipient, amount: i.into() });
    }
    let calls = build(token, input.span(), denied).unwrap();
    assert!(calls.len() == n);
    if n != 0 {
        let last = *calls.at(n - 1);
        assert!(last.to == token);
        assert!(last.selector == selector!("transfer"));
        assert!(last.calldata == array![123, (n - 1).into(), 0].span());
        assert!(inspect(last, denied));
    }
}

#[test]
fn empty() {
    run(0);
}

#[test]
fn one() {
    run(1);
}

#[test]
fn batch() {
    run(96);
}

#[test]
fn large() {
    run(256);
}

#[test]
fn blocked() {
    let token: ContractAddress = 200.try_into().unwrap();
    let recipient: ContractAddress = 42.try_into().unwrap();
    let rows = array![Transfer { recipient, amount: 99 }];
    assert!(build(token, rows.span(), recipient).is_none());
}

#[test]
fn too_large() {
    let token: ContractAddress = 200.try_into().unwrap();
    let recipient: ContractAddress = 42.try_into().unwrap();
    let rows = array![Transfer { recipient, amount: u256 { high: 1, low: 0 } }];
    assert!(build(token, rows.span(), token).is_none());
}

#[test]
fn hostile() {
    let to: ContractAddress = 200.try_into().unwrap();
    let denied: ContractAddress = 42.try_into().unwrap();
    let selector = selector!("transfer");
    let short = Call { to, selector, calldata: array![123, 9].span() };
    let long = Call { to, selector, calldata: array![123, 9, 0, 0].span() };
    let neg = Call { to, selector, calldata: array![-1, 9, 0].span() };
    let over = Call { to, selector, calldata: array![123, -1, 0].span() };
    assert!(!inspect(short, denied));
    assert!(!inspect(long, denied));
    assert!(!inspect(neg, denied));
    assert!(!inspect(over, denied));
}
