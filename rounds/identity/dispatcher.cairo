// Paired driver prepends the public functions from ledger.cairo.
#[starknet::interface]
pub trait IBroker<T> {
    fn plan(self: @T, tokens: Span<ContractAddress>, payload: Span<felt252>) -> Array<Call>;
    fn ask(self: @T, orders: Array<u256>, indexes: Span<u32>) -> Array<Option<u256>>;
}

#[starknet::contract]
mod broker {
    use super::{Call, ContractAddress, distribute, select};

    #[storage]
    struct Storage {}

    #[abi(embed_v0)]
    impl Broker of super::IBroker<ContractState> {
        fn plan(
            self: @ContractState, tokens: Span<ContractAddress>, payload: Span<felt252>,
        ) -> Array<Call> {
            distribute(tokens, payload, selector!("multicall"))
        }

        fn ask(
            self: @ContractState, orders: Array<u256>, indexes: Span<u32>,
        ) -> Array<Option<u256>> {
            let mut out = array![];
            for index in indexes {
                out.append(select(@orders, *index));
            }
            out
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{IBrokerDispatcherTrait, IBrokerLibraryDispatcher, broker};

    fn plan(n: u32, width: u32) {
        let contract = IBrokerLibraryDispatcher { class_hash: broker::TEST_CLASS_HASH };
        let mut tokens = array![];
        let mut data = array![7777];
        for i in 0..n {
            let id: felt252 = (i + 10).into();
            tokens.append(id.try_into().unwrap());
        }
        for i in 0..width {
            data.append(i.into());
        }
        data.append(9999);
        let payload = data.span().slice(1, width);
        let out = contract.plan(tokens.span(), payload);
        assert!(out.len() == n);
        for i in 0..n {
            let call = *out.at(i);
            assert!(call.to == *tokens.at(i));
            assert!(call.selector == selector!("multicall"));
            assert!(call.calldata == payload);
        }
    }

    #[test]
    fn empty() {
        plan(0, 0);
        plan(3, 0);
    }

    #[test]
    fn one() {
        plan(1, 3);
    }

    #[test]
    fn transfer() {
        plan(128, 3);
    }

    #[test]
    fn distribution() {
        plan(32, 64);
    }

    fn ask(n: u32, k: u32) {
        let contract = IBrokerLibraryDispatcher { class_hash: broker::TEST_CLASS_HASH };
        let mut orders = array![];
        let mut indexes = array![];
        for i in 0..n {
            orders.append(u256 { low: i.into(), high: 77 });
        }
        for i in 0..k {
            indexes.append((i * 31) % (n + 1));
        }
        indexes.append(n);
        let result = contract.ask(orders, indexes.span());
        assert!(result.len() == k + 1);
        for i in 0..k {
            let index = *indexes.at(i);
            if index < n {
                assert!(*result.at(i) == Some(u256 { low: index.into(), high: 77 }));
            } else {
                assert!((*result.at(i)).is_none());
            }
        }
        assert!((*result.at(k)).is_none());
    }

    #[test]
    fn one_order() {
        ask(1, 1);
    }

    #[test]
    fn no_orders() {
        ask(0, 1);
        ask(8, 0);
    }

    #[test]
    fn lookup() {
        ask(256, 32);
    }

    #[test]
    fn quote_sheet() {
        ask(1024, 128);
    }
}
