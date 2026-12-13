#[derive(Copy, Drop, Serde)]
pub struct Invoice {
    pub code: u16,
    pub amount: u64,
    pub enabled: bool,
}

pub fn invoices(ref raw: Span<felt252>) -> Option<Array<Invoice>> {
    Serde::deserialize(ref raw)
}
