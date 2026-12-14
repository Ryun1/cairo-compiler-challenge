#[derive(Copy, Drop, Serde)]
struct Wire {
    a: u64,
    b: u64,
    c: u64,
}

#[inline(never)]
fn normalize(ref data: Span<felt252>) -> Option<(u8, u16, u32)> {
    let wire: Wire = Serde::deserialize(ref data)?;
    Some((wire.a.try_into()?, wire.b.try_into()?, wire.c.try_into()?))
}

#[test]
fn early() {
    let mut data = array![-1, 5, 8, 13].span();
    assert!(normalize(ref data).is_none());
    assert!(data == array![5, 8, 13].span());
}

#[test]
fn late() {
    let mut data = array![256, 5, 8, 13].span();
    assert!(normalize(ref data).is_none());
    assert!(data == array![13].span());
}

#[test]
fn truncated() {
    let mut data = array![1, 5].span();
    assert!(normalize(ref data).is_none());
    assert!(data.is_empty());
}

#[test]
fn cursor() {
    let mut data = array![1, 5, 8, 13].span();
    assert!(normalize(ref data) == Some((1, 5, 8)));
    assert!(data == array![13].span());
}

#[inline(never)]
fn wide(mut data: Span<felt252>) -> Option<u64> {
    let wire: Wire = Serde::deserialize(ref data)?;
    Some(wire.a)
}

#[test]
fn preserved() {
    assert!(wide(array![65536, 1, 2].span()) == Some(65536));
    assert!(wide(array![256, 1, -1].span()).is_none());
}

#[inline(never)]
fn distinct(mut data: Span<felt252>) -> Option<(u8, u16, u32)> {
    let wire: Wire = Serde::deserialize(ref data)?;
    let a: u8 = wire.a.try_into().expect('bad label');
    Some((a, wire.b.try_into()?, wire.c.try_into()?))
}

#[test]
fn bad_wire() {
    assert!(distinct(array![256, 1, -1].span()).is_none());
}

#[test]
#[should_panic(expected: ('bad label',))]
fn bad_label() {
    let _ = distinct(array![256, 1, 2].span());
}

#[inline(never)]
fn boxed(ref data: Span<felt252>) -> Option<Wire> {
    Serde::deserialize(ref data)
}

#[inline(never)]
fn explicit(mut data: Span<felt252>) -> Option<(u8, u16, u32)> {
    let wire = boxed(ref data)?;
    Some((wire.a.try_into()?, wire.b.try_into()?, wire.c.try_into()?))
}

#[test]
fn policy() {
    assert!(explicit(array![2, 1, 3].span()) == Some((2, 1, 3)));
    assert!(explicit(array![256, 1, 3].span()).is_none());
}

#[inline(never)]
fn signal(mut data: Span<felt252>, ref log: Array<u64>) -> Option<(u8, u16, u32)> {
    let wire: Wire = Serde::deserialize(ref data)?;
    log.append(wire.a);
    Some((wire.a.try_into()?, wire.b.try_into()?, wire.c.try_into()?))
}

#[test]
fn visible() {
    let mut log = array![];
    assert!(signal(array![256, 1, 3].span(), ref log).is_none());
    assert!(signal(array![256, 1, -1].span(), ref log).is_none());
    assert!(log == array![256]);
}

#[derive(Copy, Drop)]
struct Message {
    a: u64,
    b: u64,
    c: u64,
}

impl MessageSerde of Serde<Message> {
    fn serialize(self: @Message, ref output: Array<felt252>) {
        self.c.serialize(ref output);
        self.b.serialize(ref output);
        self.a.serialize(ref output);
    }
    fn deserialize(ref serialized: Span<felt252>) -> Option<Message> {
        let c: u64 = Serde::deserialize(ref serialized)?;
        let b: u64 = Serde::deserialize(ref serialized)?;
        let a: u64 = Serde::deserialize(ref serialized)?;
        assert!(b != 999, "reserved");
        Some(Message { a, b, c })
    }
}

#[inline(never)]
fn custom(mut data: Span<felt252>) -> Option<(u8, u16, u32)> {
    let wire: Message = Serde::deserialize(ref data)?;
    Some((wire.a.try_into()?, wire.b.try_into()?, wire.c.try_into()?))
}

#[test]
fn custom_order() {
    assert!(custom(array![65536, 1, 2].span()) == Some((2, 1, 65536)));
}

#[test]
#[should_panic(expected: "reserved")]
fn custom_failure() {
    let _ = custom(array![1, 999, 256].span());
}

#[derive(Drop, Serde)]
struct Dynamic {
    a: u64,
    b: u64,
    labels: Array<felt252>,
}

#[inline(never)]
fn list(mut data: Span<felt252>) -> Option<(u8, u16, u32)> {
    let msg: Dynamic = Serde::deserialize(ref data)?;
    Some((msg.a.try_into()?, msg.b.try_into()?, msg.labels.len()))
}

#[test]
fn variable_shape() {
    assert!(list(array![1, 2, 3, 4, 5, 6].span()) == Some((1, 2, 3)));
    assert!(list(array![1, 2, 4, 4, 5, 6].span()).is_none());
}
