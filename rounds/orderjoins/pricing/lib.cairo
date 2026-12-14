#[derive(Copy, Drop, Serde)]
pub struct Order {
    quote: u8,
    cap: u8,
    limit: u8,
}

#[starknet::interface]
pub trait IPricing<T> {
    fn settle(ref self: T, records: Span<Order>) -> u128;
    fn total(self: @T) -> u128;
}

#[starknet::contract]
mod pricing {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Order;

    #[storage]
    struct Storage {
        billed: u128,
    }

    #[abi(embed_v0)]
    impl Pricing of super::IPricing<ContractState> {
        fn settle(ref self: ContractState, records: Span<Order>) -> u128 {
            let mut billed = self.billed.read();
            for record in records {
                let Order { quote, cap, limit } = *record;
                let a: u128 = quote.into();
                let b: u128 = cap.into();
                let c: u128 = limit.into();
                let capped = if a < b { a } else { b };
                let amount = if capped < c { capped } else { c };
                assert!(amount <= a, "quote");
                assert!(amount <= b, "cap");
                assert!(amount <= c, "limit");
                billed += amount;
            }
            self.billed.write(billed);
            billed
        }

        fn total(self: @ContractState) -> u128 {
            self.billed.read()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Order, IPricingDispatcherTrait, IPricingLibraryDispatcher, pricing};

    fn run(n: u32, expected: u128) {
        let pricing = IPricingLibraryDispatcher { class_hash: pricing::TEST_CLASS_HASH };
        let initial = Order { quote: 255, cap: 255, limit: 255 };
        assert!(pricing.settle(array![initial].span()) == 255);
        let mut records = array![];
        for i in 0..n {
            let value: u8 = i.try_into().unwrap();
            records.append(Order { quote: value, cap: 255 - value, limit: value });
        }
        assert!(pricing.settle(records.span()) == expected);
        assert!(pricing.total() == expected);
    }

    #[test]
    fn empty() {
        run(0, 255);
    }

    #[test]
    fn one() {
        run(1, 255);
    }

    #[test]
    fn batch() {
        run(64, 2271);
    }

    #[test]
    fn large() {
        run(256, 16511);
    }

    #[test]
    fn single() {
        let pricing = IPricingLibraryDispatcher { class_hash: pricing::TEST_CLASS_HASH };
        let row = Order { quote: 0, cap: 0, limit: 0 };
        assert!(pricing.settle(array![row].span()) == 0);
        assert!(pricing.total() == 0);
    }
}
