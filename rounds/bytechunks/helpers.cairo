#[inline(never)]
fn decode(mut wire: Span<felt252>) -> ByteArray {
    let raw = wire;
    let text: ByteArray = Serde::deserialize(ref wire).expect('bad encoding');
    assert!(wire.len() == 0);
    let mut output = array![];
    text.serialize(ref output);
    assert!(output.span() == raw);
    text
}

#[inline(never)]
fn reject(mut wire: Span<felt252>) {
    let result: Option<ByteArray> = Serde::deserialize(ref wire);
    assert!(result.is_none());
}

#[inline(never)]
fn verify(data: @ByteArray, expected: Span<u8>) {
    let span = data.span();
    assert!(span.len() == expected.len());
    assert!(read_all(span).span() == expected);
    let reversed = data.rev();
    let mut backwards = view(@reversed);
    let mut copy = expected;
    while let Some(byte) = copy.pop_back() {
        assert!(backwards.next() == Some(*byte));
    };
    assert!(backwards.next().is_none());
    assert!(backwards.next().is_none());
    let mut it = view(data);
    let mut bytes = expected;
    let cloned = it.clone();
    while let Some(byte) = bytes.pop_front() {
        assert!(it.next() == Some(*byte));
    };
    assert!(it.next().is_none());
    assert!(it.next().is_none());
    let original: Array<u8> = cloned.collect();
    assert!(original.span() == expected);
}

#[inline(never)]
fn part(source: @ByteArray, lo: u32, hi: u32, expected: Span<u8>) {
    let span = source.span().get(lo..hi).unwrap();
    assert!(read_all(span).span() == expected);
    let mut it = span.into_iter();
    if let Some(byte) = it.next() {
        assert!(byte == *expected.at(0));
        let copy = it.clone();
        let tail: Array<u8> = copy.collect();
        assert!(tail.span() == expected.slice(1, expected.len()-1));
        let also: Array<u8> = it.collect();
        assert!(also == tail);
    } else {
        assert!(expected.len() == 0);
        assert!(it.next().is_none());
    }
}
