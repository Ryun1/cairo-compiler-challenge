#[derive(Copy, Drop, Serde)]
pub struct Payment {
    merchant: u64,
    platform_fee: u32,
    carrier: u32,
    dispatch_fee: u16,
}

#[derive(Copy, Drop, Serde)]
pub struct Payroll {
    wages: u128,
    insurance: u128,
    withholding: u128,
    retirement: u128,
    reimbursements: u128,
    transfer_fee: u128,
}

#[starknet::interface]
pub trait ISettlement<T> {
    fn fund(ref self: T, amount: u256);
    fn debit(ref self: T, items: Span<Payment>) -> u256;
    fn payroll(ref self: T, items: Span<Payroll>) -> u256;
    fn balance(self: @T) -> u256;
}

#[starknet::contract]
mod settlement {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::{Payment, Payroll};

    #[storage]
    struct Storage {
        available: u256,
    }

    #[abi(embed_v0)]
    impl Settlement of super::ISettlement<ContractState> {
        fn fund(ref self: ContractState, amount: u256) {
            self.available.write(self.available.read() + amount);
        }

        fn debit(ref self: ContractState, items: Span<Payment>) -> u256 {
            let mut available = self.available.read();
            for item in items {
                let Payment { merchant, platform_fee, carrier, dispatch_fee } = *item;
                available = available
                    - merchant.into() - platform_fee.into() - carrier.into() - dispatch_fee.into();
            }
            self.available.write(available);
            available
        }

        fn payroll(ref self: ContractState, items: Span<Payroll>) -> u256 {
            let mut available = self.available.read();
            for item in items {
                let Payroll { wages, insurance, withholding, retirement, reimbursements, transfer_fee } = *item;
                available = available - wages.into() - insurance.into() - withholding.into()
                    - retirement.into() - reimbursements.into() - transfer_fee.into();
            }
            self.available.write(available);
            available
        }

        fn balance(self: @ContractState) -> u256 {
            self.available.read()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Payment, Payroll, ISettlementDispatcherTrait, ISettlementLibraryDispatcher, settlement};

    fn run(count: u32, amount: u256, expected: u256) {
        let contract = ISettlementLibraryDispatcher { class_hash: settlement::TEST_CLASS_HASH };
        contract.fund(amount);
        let mut items = array![];
        for i in 0..count {
            items.append(Payment { merchant: i.into(), platform_fee: 25, carrier: 10, dispatch_fee: 5 });
        }
        assert!(contract.debit(items.span()) == expected);
        assert!(contract.balance() == expected);
    }

    #[test]
    fn empty() { run(0, 5000, 5000); }

    #[test]
    fn one() { run(1, 5000, 4960); }

    #[test]
    fn batch() { run(64, 5000, 424); }

    fn payroll(initial: u256, each: u128, expected: u256) {
        let contract = ISettlementLibraryDispatcher { class_hash: settlement::TEST_CLASS_HASH };
        contract.fund(initial);
        let mut items = array![];
        for _ in 0..64_u32 {
            items.append(Payroll { wages: each, insurance: each, withholding: each,
                retirement: each, reimbursements: each, transfer_fee: each });
        }
        assert!(contract.payroll(items.span()) == expected);
        assert!(contract.balance() == expected);
    }

    #[test]
    fn salary_batch() { payroll(100000, 250, 4000); }

    #[test]
    fn salary_carry() { payroll(u256 { low: 0, high: 384 }, 0xffffffffffffffffffffffffffffffff, 384); }

    #[test]
    fn batch_borrow() {
        let contract = ISettlementLibraryDispatcher { class_hash: settlement::TEST_CLASS_HASH };
        contract.fund(u256 { low: 0, high: 1 });
        let mut items = array![];
        for _ in 0..64_u32 {
            items.append(Payment { merchant: 0xffffffffffffffff, platform_fee: 1, carrier: 0, dispatch_fee: 0 });
        }
        let expected: u256 = 340282366920938462282782986714356908032;
        assert!(contract.debit(items.span()) == expected);
        assert!(contract.balance() == expected);
    }

    #[test]
    fn drained() { run(64, 4576, 0); }
}
