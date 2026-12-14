#[derive(Copy, Drop, Serde)]
pub struct Line {
    amount: u128,
    units: u32,
    total: u128,
    discount_bps: u16,
}

#[starknet::interface]
pub trait IBilling<T> {
    fn credit(ref self: T, amount: u256);
    fn settle(ref self: T, lines: Span<Line>) -> u256;
    fn available(self: @T) -> u256;
}

#[starknet::contract]
mod billing {
    use core::num::traits::WideMul;
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Line;

    #[storage]
    struct Storage {
        balance: u256,
    }

    #[abi(embed_v0)]
    impl Billing of super::IBilling<ContractState> {
        fn credit(ref self: ContractState, amount: u256) {
            self.balance.write(self.balance.read() + amount);
        }

        fn settle(ref self: ContractState, lines: Span<Line>) -> u256 {
            let mut balance = self.balance.read();
            for line in lines {
                let Line { amount, units, total, discount_bps } = *line;
                let charge: u128 = (amount.wide_mul(units.into()) / total.into())
                    .try_into().expect('charge overflow');
                let discount: u128 = (charge.wide_mul(discount_bps.into()) / 10000)
                    .try_into().expect('discount overflow');
                balance = balance - (charge - discount).into();
            }
            self.balance.write(balance);
            balance
        }

        fn available(self: @ContractState) -> u256 { self.balance.read() }
    }
}

#[cfg(test)]
mod tests {
    use super::{Line, IBillingDispatcherTrait, IBillingLibraryDispatcher, billing};

    fn run(count: u32, amount: u128, total: u128, bps: u16, expected: u256) {
        let contract = IBillingLibraryDispatcher { class_hash: billing::TEST_CLASS_HASH };
        contract.credit(u256 { low: 0, high: 256 });
        let mut lines = array![];
        for i in 0..count {
            lines.append(Line { amount, units: i + 1, total, discount_bps: bps });
        }
        assert!(contract.settle(lines.span()) == expected);
        assert!(contract.available() == expected);
    }

    #[test]
    fn empty() {
        run(0, 0, 0, 0, u256 { low: 0, high: 256 });
    }

    #[test]
    fn one() {
        run(1, 12345, 6, 500, u256 { low: 340282366920938463463374607431768209501, high: 255 });
    }

    #[test]
    fn regular() {
        run(64, 1000003, 73, 817, u256 { low: 340282366920938463463374607431742046114, high: 255 });
    }

    #[test]
    fn large() {
        run(256, 1000000000000000000000, 300, 2500, u256 { low: 340282366920938381223374607431768211456, high: 255 });
    }

    #[test]
    fn small_share() {
        run(64, 1000000000000000000000000000, 1000000000000000000000, 500, u256 { low: 340282366920938463463374607429792211456, high: 255 });
    }

    #[test]
    fn high_limb() {
        run(64, 340282366920938463463374607431768211455, 64, 3333, u256 { low: 113058816409481804485706213319204988267, high: 234 });
    }
}
