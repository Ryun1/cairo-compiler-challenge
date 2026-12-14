fn data() -> Span<u32> {
    array![100, 200, 3, 5, 7, 11, 13, 17, 999].span().slice(2, 6)
}

#[inline(never)]
fn overlap(input: Span<u32>, stop: usize) -> u32 {
    let mut i = 0;
    let mut r = 0;
    while i < stop {
        r += *input.at(i) + *input.at(i + 1);
        i += 1;
    }
    r
}

#[test]
fn overlapping() {
    assert!(overlap(data(), 5) == 92);
}

#[inline(never)]
fn gaps(input: Span<u32>, stop: usize) -> u32 {
    let mut i = 0;
    let mut r = 0;
    while i < stop {
        r += *input.at(i) + *input.at(i + 1);
        i += 3;
    }
    r
}

#[test]
fn gap() {
    assert!(gaps(data(), 6) == 32);
}

#[inline(never)]
fn wrong_offset(input: Span<u32>, stop: usize) -> u32 {
    let mut i = 0;
    let mut r = 0;
    while i < stop {
        r += *input.at(i) + *input.at(i + 2);
        i += 2;
    }
    r
}

#[test]
fn spacing() {
    assert!(wrong_offset(data(), 4) == 30);
}

#[inline(never)]
fn descending(input: Span<u32>) -> u32 {
    let mut i = 0;
    let mut r = 0;
    while i < input.len() {
        r += 2 * *input.at(i + 1) + *input.at(i);
        i += 2;
    }
    r
}

#[test]
fn reversed() {
    assert!(descending(data()) == 89);
}

#[inline(never)]
fn odd(input: Span<u32>, start: u32) -> u32 {
    let mut i = start;
    let mut r = 0;
    while i < 5 {
        r += *input.at(i) + *input.at(i + 1);
        i += 2;
    }
    r
}

#[test]
fn origin() {
    assert!(odd(data(), 1) == 36);
}

#[inline(never)]
fn observe(input: Span<u32>, end: usize) -> (u32, usize) {
    let mut i = 0;
    let mut r = 0;
    while i < end {
        r += *input.at(i) + *input.at(i + 1);
        if r > 15 { return (r, input.len()); }
        i += 2;
    }
    (r, input.len())
}

#[test]
fn visible() {
    assert!(observe(data(), 6) == (26, 6));
}

#[inline(never)]
fn dynamic(input: Span<u32>, end: usize, increment: usize) -> u32 {
    let mut i = 0;
    let mut r = 0;
    while i < end {
        r += *input.at(i) + *input.at(i + 1);
        i += increment;
    }
    r
}

#[test]
fn variable() {
    assert!(dynamic(data(), 5, 4) == 38);
}

#[inline(never)]
fn skipped(input: Span<u32>, end: usize) -> u32 {
    let mut i = 0;
    let mut r = 0;
    while i < end {
        let q = *input.at(i);
        if q != 7 { r += q + *input.at(i + 1); }
        i += 2;
    }
    r
}

#[test]
fn bypass() {
    assert!(skipped(data(), 6) == 38);
}

#[inline(never)]
fn reset(input: Span<u32>, end: usize) -> u32 {
    let mut i = 0;
    let mut r = 0;
    while i < end {
        r += *input.at(i) + *input.at(i + 1);
        i = if r == 8 { 0 } else { i + 2 };
    }
    r
}

#[test]
fn restart() {
    assert!(reset(data(), 6) == 64);
}

#[inline(never)]
fn scaled(input: Span<u32>, stop: usize) -> u32 {
    let mut r = 0;
    for j in 0..stop {
        let i = 3 * j;
        r += *input.at(i) + *input.at(i + 1);
    }
    r
}

#[test]
fn scale() {
    assert!(scaled(data(), 2) == 32);
}

#[inline(never)]
fn shifted(input: Span<u32>, stop: usize) -> u32 {
    let mut r = 0;
    for j in 1..stop {
        let i = 2 * j;
        r += *input.at(i) + *input.at(i + 1);
    }
    r
}

#[test]
fn range_start() {
    assert!(shifted(data(), 3) == 48);
}

#[inline(never)]
fn tail(input: Span<u32>, other: Span<u32>, end: usize) -> u32 {
    let mut i = 0;
    let mut data = input;
    let mut r = 0;
    while i < end {
        r += *data.at(i) + *data.at(i + 1);
        data = other;
        i += 2;
    }
    r
}

#[test]
fn replacement() {
    assert!(tail(data(), array![1,2,3,4,5,6].span(), 6) == 26);
}
