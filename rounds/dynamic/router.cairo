// A packet contains a length-prefixed payload with an optional trailer.
#[inline(never)]
pub fn payloads(packets: Span<Span<felt252>>) -> Option<Array<Span<felt252>>> {
    let mut out = array![];
    for p in packets {
        let mut input = *p;
        let payload: Span<felt252> = Serde::deserialize(ref input)?;
        out.append(payload);
    }
    Some(out)
}

// A route including its payload length must consume all input.
#[inline(never)]
pub fn exact(packets: Span<Span<felt252>>) -> Option<Array<Span<felt252>>> {
    let mut out = array![];
    for p in packets {
        let mut input = *p;
        let payload: Span<felt252> = Serde::deserialize(ref input)?;
        if !input.is_empty() {
            return None;
        }
        out.append(payload);
    }
    Some(out)
}

// Walk a sequence of length-prefixed messages without copying their bodies.
#[inline(never)]
pub fn tags(mut input: Span<felt252>) -> Option<Array<felt252>> {
    let mut out = array![];
    while !input.is_empty() {
        let _: Span<felt252> = Serde::deserialize(ref input)?;
        let tag = *input.pop_front()?;
        out.append(tag);
    }
    Some(out)
}

// The meter needs each length, never the packet contents.
#[inline(never)]
pub fn meter(packets: Span<Span<felt252>>) -> Option<u64> {
    let mut total = 0_u64;
    for p in packets {
        let mut input = *p;
        let data: Span<felt252> = Serde::deserialize(ref input)?;
        total += data.len().into();
    }
    Some(total)
}

fn packets(n: u32) -> Array<Span<felt252>> {
    let mut inputs = array![];
    for i in 0..n {
        inputs.append(array![3, 0x31, i.into(), 0].span());
    }
    inputs
}

fn check(n: u32, strict: bool) {
    let batch = packets(n);
    let outputs = if strict { exact(batch.span()) } else { payloads(batch.span()) }.unwrap();
    assert!(outputs.len() == n);
    if n != 0 {
        assert!(*outputs.at(0) == array![0x31, 0, 0].span());
        assert!(*outputs.at(n - 1) == array![0x31, (n - 1).into(), 0].span());
    }
}

fn skim(n: u32) {
    let mut input = array![];
    for i in 0..n {
        input.append(2);
        input.append(0x31);
        input.append(1);
        input.append(i.into());
    }
    let result = tags(input.span()).unwrap();
    assert!(result.len() == n);
    if n != 0 {
        assert!(*result.at(n - 1) == (n - 1).into());
    }
}

#[test]
fn empty() {
    check(0, false);
    check(0, true);
    skim(0);
    assert!(meter(array![].span()) == Some(0));
}

#[test]
fn one() {
    check(1, false);
}

#[test]
fn one_exact() {
    check(1, true);
}

#[test]
fn one_tag() {
    skim(1);
}

#[test]
fn batch() {
    check(256, false);
}

#[test]
fn batch_exact() {
    check(256, true);
}

#[test]
fn batch_tags() {
    skim(256);
}

#[test]
fn batch_meter() {
    assert!(meter(packets(256).span()) == Some(768));
}

#[test]
fn short() {
    let input = array![array![2, 8, 9].span(), array![2, 8].span()].span();
    assert!(payloads(input).is_none());
    assert!(exact(input).is_none());
    assert!(meter(input).is_none());
    assert!(tags(array![1, 7].span()).is_none());
    assert!(tags(array![0, 7, 2, 8].span()).is_none());
}

#[test]
fn trailer() {
    let input = array![array![0, 8].span(), array![1, 9, 10].span()].span();
    assert!(payloads(input).unwrap() == array![array![].span(), array![9].span()]);
    assert!(exact(input).is_none());
    assert!(meter(input) == Some(1));
    assert!(tags(array![0, 8, 1, 9, 10].span()).unwrap() == array![8, 10]);
}
