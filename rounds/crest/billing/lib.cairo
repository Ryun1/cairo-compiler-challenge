#[derive(Copy, Drop, Serde)]
pub struct Discounts {
    local: u8,
    transit: u8,
    terminal: u8,
}

#[starknet::interface]
pub trait IUsage<T> {
    fn settle(ref self: T, records: Span<Discounts>) -> u128;
    fn total(self: @T) -> u128;
}

#[starknet::contract]
mod usage {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Discounts;

    #[storage]
    struct Storage {
        billed: u128,
    }

    #[abi(embed_v0)]
    impl Usage of super::IUsage<ContractState> {
        fn settle(ref self: ContractState, records: Span<Discounts>) -> u128 {
            let mut billed = self.billed.read();
            for record in records {
                let Discounts { local, transit, terminal } = *record;
                let a: u128 = local.into();
                let b: u128 = transit.into();
                let c: u128 = terminal.into();
                billed = billed + 256 - a + 512 - b + 512 - c + 256;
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
    use super::{Discounts, IUsageDispatcherTrait, IUsageLibraryDispatcher, usage};

    fn run(n: u32, expected: u128) {
        let usage = IUsageLibraryDispatcher { class_hash: usage::TEST_CLASS_HASH };
        let initial = Discounts { local: 255, transit: 255, terminal: 255 };
        assert!(usage.settle(array![initial].span()) == 771);
        let mut records = array![];
        for i in 0..n {
            let value: u8 = i.try_into().unwrap();
            records.append(Discounts { local: value, transit: 255 - value, terminal: value });
        }
        assert!(usage.settle(records.span()) == expected);
        assert!(usage.total() == expected);
    }

    #[test]
    fn empty() {
        run(0, 771);
    }

    #[test]
    fn one() {
        run(1, 2052);
    }

    #[test]
    fn batch() {
        run(64, 80739);
    }

    #[test]
    fn large() {
        run(256, 296067);
    }

    #[test]
    fn single() {
        let usage = IUsageLibraryDispatcher { class_hash: usage::TEST_CLASS_HASH };
        let row = Discounts { local: 0, transit: 0, terminal: 0 };
        assert!(usage.settle(array![row].span()) == 1536);
        assert!(usage.total() == 1536);
    }
}
