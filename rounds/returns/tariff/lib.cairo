#[derive(Copy, Drop, Serde)]
pub struct Delivery {
    zone: u8,
    fallback: u16,
    surcharge: u16,
}

#[starknet::interface]
pub trait IBilling<T> {
    fn charge(ref self: T, items: Span<Delivery>) -> u64;
    fn balance(self: @T) -> u64;
}

#[starknet::contract]
mod billing {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Delivery;

    #[storage]
    struct Storage {
        due: u64,
    }

    fn rate(zone: u8, fallback: u16) -> u64 {
        match zone {
            0 => 90,
            1 => 125,
            2 => 180,
            3 => 240,
            4 => 310,
            5 => 350,
            6 => 415,
            7 => 490,
            8 => 530,
            9 => 615,
            10 => 760,
            11 => 890,
            _ => fallback.into(),
        }
    }

    #[abi(embed_v0)]
    impl Billing of super::IBilling<ContractState> {
        fn charge(ref self: ContractState, items: Span<Delivery>) -> u64 {
            let mut due = self.due.read();
            for item in items {
                let Delivery { zone, fallback, surcharge } = *item;
                let base = rate(zone, fallback);
                let price: u32 = (base + surcharge.into()).try_into().unwrap();
                due += price.into();
            }
            self.due.write(due);
            due
        }
        fn balance(self: @ContractState) -> u64 {
            self.due.read()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Delivery, IBillingDispatcherTrait, IBillingLibraryDispatcher, billing};

    fn run(n: u32, expected: u64) {
        let contract = IBillingLibraryDispatcher { class_hash: billing::TEST_CLASS_HASH };
        let first = Delivery { zone: 255, fallback: 65535, surcharge: 65535 };
        assert!(contract.charge(array![first].span()) == 131070);
        let mut items = array![];
        for i in 0..n {
            items.append(Delivery { zone: (i % 16).try_into().unwrap(), fallback: 999, surcharge: 10 });
        }
        assert!(contract.charge(items.span()) == expected);
        assert!(contract.balance() == expected);
    }

    #[test]
    fn one() {
        run(1, 131170);
    }

    #[test]
    fn batch() {
        run(64, 167674);
    }

    #[test]
    fn empty() {
        run(0, 131070);
    }
}
