pub fn exact(mut input: Span<felt252>) -> Option<Span<felt252>> {
    let data: Span<felt252> = Serde::deserialize(ref input)?;
    if input.is_empty() { Some(data) } else { None }
}
