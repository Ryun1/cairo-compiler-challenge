#[inline(never)]
fn required(ref data: Span<felt252>) -> Option<Invoice> {
    Serde::deserialize(ref data)
}

fn pinned(ref data: Span<felt252>) -> u32 {
    match required(ref data) {
        Some(_) => pinned(ref data),
        None => data.len(),
    }
}

#[test]
fn never_inline() {
    let mut data = array![4, 10, 1, 65536, 3, 1].span();
    assert!(pinned(ref data) == 2);
    assert!(data == array![3, 1].span());
}

#[test]
fn scalar_array() {
    let mut data = array![3, 0, 65535, 1, 98].span();
    let a: Array<u16> = Serde::deserialize(ref data).unwrap();
    assert!(a == array![0, 65535, 1]);
    assert!(data.len() == 1);
}

#[test]
fn nested_array() {
    let mut data = array![2, 2, 893, 92, 1, 1, 55].span();
    let a: Array<Array<u16>> = Serde::deserialize(ref data).unwrap();
    assert!(a.len() == 2);
    assert!(data == array![55].span());
}

#[test]
fn scalar_encode() {
    let items = array![5_u32, 7, 17];
    let mut output = array![];
    items.serialize(ref output);
    assert!(output == array![3, 5, 7, 17]);
}
