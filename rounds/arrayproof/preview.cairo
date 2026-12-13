// run.py prepends the unmodified policy, inspect and build functions from relay.cairo.
#[starknet::interface]
pub trait IPreview<T> {
    fn preview(
        self: @T, token: ContractAddress, entries: Span<Transfer>, denied: ContractAddress,
    ) -> Option<Array<Call>>;
    fn accepts(self: @T, call: Call, denied: ContractAddress) -> bool;
}

#[starknet::contract]
mod wallet {
    use super::{Call, ContractAddress, Transfer, build, inspect};

    #[storage]
    struct Storage {}

    #[abi(embed_v0)]
    impl Preview of super::IPreview<ContractState> {
        fn preview(
            self: @ContractState,
            token: ContractAddress,
            entries: Span<Transfer>,
            denied: ContractAddress,
        ) -> Option<Array<Call>> {
            build(token, entries, denied)
        }

        fn accepts(self: @ContractState, call: Call, denied: ContractAddress) -> bool {
            inspect(call, denied)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{
        Call, ContractAddress, IPreviewDispatcherTrait, IPreviewLibraryDispatcher, Transfer, wallet,
    };

    fn query(n: u32) {
        let contract = IPreviewLibraryDispatcher { class_hash: wallet::TEST_CLASS_HASH };
        let token: ContractAddress = 200.try_into().unwrap();
        let denied: ContractAddress = 42.try_into().unwrap();
        let recipient: ContractAddress = 123.try_into().unwrap();
        let mut entries = array![];
        for i in 0..n {
            entries.append(Transfer { recipient, amount: i.into() });
        }
        let calls = contract.preview(token, entries.span(), denied).unwrap();
        assert!(calls.len() == n);
        if n > 0 {
            let first = *calls.at(0);
            let last = *calls.at(n - 1);
            assert!(first.to == token);
            assert!(last.to == token);
            assert!(first.selector == selector!("transfer"));
            assert!(last.selector == first.selector);
            assert!(first.calldata == array![123, 0, 0].span());
            assert!(last.calldata == array![123, (n - 1).into(), 0].span());
            assert!(contract.accepts(last, denied));
        }
    }

    #[test]
    fn empty() {
        query(0);
    }

    #[test]
    fn one() {
        query(1);
    }

    #[test]
    fn batch() {
        query(96);
    }

    #[test]
    fn large() {
        query(256);
    }

    #[test]
    fn denied() {
        let contract = IPreviewLibraryDispatcher { class_hash: wallet::TEST_CLASS_HASH };
        let token: ContractAddress = 200.try_into().unwrap();
        let denied: ContractAddress = 42.try_into().unwrap();
        let entry = Transfer { recipient: denied, amount: 19 };
        assert!(contract.preview(token, array![entry].span(), denied).is_none());
    }

    #[test]
    fn external() {
        let contract = IPreviewLibraryDispatcher { class_hash: wallet::TEST_CLASS_HASH };
        let to: ContractAddress = 200.try_into().unwrap();
        let denied: ContractAddress = 42.try_into().unwrap();
        let selector = selector!("transfer");
        let short = Call { to, selector, calldata: array![123, 1].span() };
        let bad = Call { to, selector, calldata: array![123, -1, 0].span() };
        let high = Call { to, selector, calldata: array![123, 1, 1].span() };
        let long = Call { to, selector, calldata: array![123, 1, 0, 0].span() };
        assert!(!contract.accepts(short, denied));
        assert!(!contract.accepts(bad, denied));
        assert!(!contract.accepts(high, denied));
        assert!(!contract.accepts(long, denied));
    }
}
