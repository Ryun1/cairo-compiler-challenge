// The runner prepends the helpers in balances.cairo.
#[starknet::interface]
pub trait ISettlement<T> {
    fn rewards(self: @T, items: Span<(felt252, felt252)>) -> Array<(felt252, felt252, felt252)>;
    fn distribute(self: @T, items: Span<(felt252, u64)>) -> Array<(felt252, u64, u64)>;
    fn reconcile(self: @T, items: Span<(felt252, u64)>) -> Array<(felt252, u64, u64)>;
    fn count(self: @T, items: Span<u32>) -> u32;
}

#[starknet::contract]
mod settlement {
    use super::{credit, histogram, ledger, points};

    #[storage]
    struct Storage {}

    #[abi(embed_v0)]
    impl Settlement of super::ISettlement<ContractState> {
        fn rewards(
            self: @ContractState, items: Span<(felt252, felt252)>,
        ) -> Array<(felt252, felt252, felt252)> {
            points(items)
        }

        fn distribute(
            self: @ContractState, items: Span<(felt252, u64)>,
        ) -> Array<(felt252, u64, u64)> {
            credit(items)
        }

        fn reconcile(
            self: @ContractState, items: Span<(felt252, u64)>,
        ) -> Array<(felt252, u64, u64)> {
            ledger(items)
        }

        fn count(self: @ContractState, items: Span<u32>) -> u32 {
            histogram(items)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{
        ISettlementDispatcherTrait, ISettlementLibraryDispatcher, awards, payments, settlement,
        verify_credit, verify_points,
    };

    fn contract() -> ISettlementLibraryDispatcher {
        ISettlementLibraryDispatcher { class_hash: settlement::TEST_CLASS_HASH }
    }

    #[test]
    fn empty() {
        verify_points(contract().rewards(awards(0, 0).span()), 0, 0);
        verify_credit(contract().distribute(payments(0, 0).span()), 0, 0);
    }

    #[test]
    fn one() {
        verify_points(contract().rewards(awards(1, 1).span()), 1, 1);
        verify_credit(contract().distribute(payments(1, 1).span()), 1, 1);
    }

    #[test]
    fn unique_points() {
        verify_points(contract().rewards(awards(128, 128).span()), 128, 128);
    }

    #[test]
    fn unique_credit() {
        verify_credit(contract().distribute(payments(128, 128).span()), 128, 128);
    }

    #[test]
    fn repeated_points() {
        verify_points(contract().rewards(awards(1024, 8).span()), 1024, 8);
    }

    #[test]
    fn repeated_credit() {
        verify_credit(contract().distribute(payments(1024, 8).span()), 1024, 8);
    }

    #[test]
    fn mixed_credit() {
        verify_credit(contract().reconcile(payments(1024, 64).span()), 1024, 64);
    }

    #[test]
    fn baskets() {
        let mut items = array![];
        for i in 0_u32..1120 {
            items.append(i);
        }
        assert!(contract().count(items.span()) == 89040);
    }

    #[test]
    fn keys() {
        let rows = array![(-1, 1), (3, 7), (-1, -1), (0, 0), (3, 2)];
        assert!(
            contract().rewards(rows.span()) == array![(0, 0, 0), (3, 0, 9), (-1, 0, 0)],
        );
    }
}
