#[derive(Copy, Drop, Serde)]
pub enum Action {
    Pause,
    Deposit: u64,
    Charge: (u32, u32),
    Close: u16,
}

pub fn actions(ref raw: Span<felt252>) -> Option<Array<Action>> {
    Serde::deserialize(ref raw)
}
