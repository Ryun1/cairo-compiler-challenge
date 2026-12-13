#[derive(Copy, Drop)]
struct Line {
    units: u32,
    price: u32,
}

#[inline(never)]
fn total(lines: Span<Line>, mut acc: u64) -> u64 {
    for line in lines {
        if *line.units == 999 { break; }
        if *line.units == 998 { panic_with_felt252('rejected'); }
        let q: u64 = (*line.units).into();
        acc += q * (*line.price).into();
    };
    acc
}

#[inline(never)]
fn explicit(lines: Span<Line>, mut acc: u64) -> u64 {
    for line in lines {
        core::gas::withdraw_gas().expect('prepay');
        let q: u64 = (*line.units).into();
        acc += q * (*line.price).into();
    };
    acc
}
