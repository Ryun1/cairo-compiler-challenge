use starknet::{ClassHash, ContractAddress, StorePacking};

// A generic in-memory schema adapter using the standard StorePacking impls.
// No storage operation or syscall takes place inside this adapter.
#[inline]
fn retype<A, B, impl Old: StorePacking<A, felt252>, impl New: StorePacking<B, felt252>>(x: A) -> B {
    New::unpack(Old::pack(x))
}

#[derive(Copy, Drop)]
struct Position {
    owner: ContractAddress,
    market: ClassHash,
    mark: i32,
    size: i64,
    accrued: i16,
}

#[derive(Copy, Drop)]
struct Expanded {
    owner: ContractAddress,
    market: ClassHash,
    mark: i64,
    size: i128,
    accrued: i32,
}

#[inline(never)]
fn transcode(rows: Span<Position>) -> Array<Expanded> {
    let mut out = array![];
    for row in rows {
        let row = *row;
        out.append(Expanded {
            owner: retype(row.owner),
            market: retype(row.market),
            mark: retype(row.mark),
            size: retype(row.size),
            accrued: retype(row.accrued),
        });
    }
    out
}

fn check(n: u32) {
    let owner: ContractAddress = 123.try_into().unwrap();
    let market: ClassHash = 456.try_into().unwrap();
    let mut rows = array![];
    for i in 0..n {
        let delta: i64 = i.into();
        rows.append(Position { owner, market, mark: -109, size: delta - 10, accrued: 6 });
    }
    let expanded = transcode(rows.span());
    assert!(expanded.len() == n);
    if n != 0 {
        let row = *expanded.at(n - 1);
        assert!(row.owner == owner);
        assert!(row.market == market);
        assert!(row.mark == -109);
        let count: i128 = n.into();
        assert!(row.size == count - 11);
        assert!(row.accrued == 6);
    }
}

#[test]
fn adapter_empty() {
    check(0);
}

#[test]
fn adapter_single() {
    check(1);
}

#[test]
fn adapter_96() {
    check(96);
}

#[test]
fn adapter_256() {
    check(256);
}

#[inline(never)]
fn strict(x: i128) -> i16 {
    retype(x)
}

#[test]
fn signed_floor() {
    assert!(strict(-32768) == -32768);
}

#[test]
#[should_panic(expected: ('StoreI16 - non i16',))]
fn signed_too_small() {
    strict(-32769);
}

#[test]
#[should_panic(expected: ('StoreI16 - non i16',))]
fn signed_too_big() {
    strict(32768);
}
