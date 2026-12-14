#[derive(Copy, Drop, Serde)]
pub struct Usage {
    units: u64,
    price: u128,
    hours: u32,
    hourly_rate: u128,
    deliveries: u16,
    postage: u128,
}

#[starknet::interface]
pub trait IBilling<T> {
    fn credit(ref self: T, amount: u256);
    fn settle(ref self: T, items: Span<Usage>) -> u256;
    fn available(self: @T) -> u256;
}

#[starknet::contract]
mod billing {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Usage;

    #[storage]
    struct Storage {
        balance: u256,
    }

    #[abi(embed_v0)]
    impl Billing of super::IBilling<ContractState> {
        fn credit(ref self: ContractState, amount: u256) {
            self.balance.write(self.balance.read() + amount);
        }

        fn settle(ref self: ContractState, items: Span<Usage>) -> u256 {
            let mut balance = self.balance.read();
            for item in items {
                let Usage { units, price, hours, hourly_rate, deliveries, postage } = *item;
                let unit_price: u256 = price.into();
                let labor: u256 = hourly_rate.into();
                let shipping: u256 = postage.into();
                let invoice = unit_price * units.into()
                    + labor * hours.into() + shipping * deliveries.into();
                balance = balance - invoice;
            }
            self.balance.write(balance);
            balance
        }

        fn available(self: @ContractState) -> u256 { self.balance.read() }
    }
}

#[cfg(test)]
mod tests {
    use super::{Usage, IBillingDispatcherTrait, IBillingLibraryDispatcher, billing};

    fn run(count: u32, price: u128, initial: u256, expected: u256) {
        let contract = IBillingLibraryDispatcher { class_hash: billing::TEST_CLASS_HASH };
        contract.credit(initial);
        let mut items = array![];
        for i in 0..count {
            items.append(Usage {
                units: (i + 1).into(), price,
                hours: 3, hourly_rate: 25,
                deliveries: 2, postage: 10,
            });
        }
        assert!(contract.settle(items.span()) == expected);
        assert!(contract.available() == expected);
    }

    #[test]
    fn empty() { run(0, 13, 1000000, 1000000); }

    #[test]
    fn one() { run(1, 13, 1000000, 999892); }

    #[test]
    fn regular() { run(64, 13, 1000000, 966880); }

    #[test]
    fn large() { run(256, 13, 1000000, 548032); }

    #[test]
    fn high_limb() {
        run(64, 0xffffffffffffffffffffffffffffffff, u256 { low: 4000, high: 2080 }, 0);
    }

    #[test]
    fn crossing_zero() {
        run(1, 0xffffffffffffffffffffffffffffffff, u256 { low: 94, high: 1 }, 0);
    }
}
