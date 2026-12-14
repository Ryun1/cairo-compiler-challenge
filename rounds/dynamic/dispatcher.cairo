// run.py prepends the original public implementation from router.cairo.
#[starknet::interface]
pub trait IRouter<T> {
    fn routes(self: @T, input: Span<Span<felt252>>, strict: bool) -> Option<Array<Span<felt252>>>;
    fn skim(self: @T, input: Span<felt252>) -> Option<Array<felt252>>;
    fn charge(self: @T, input: Span<Span<felt252>>) -> Option<u64>;
}

#[starknet::contract]
mod wallet {
    use super::{tags, meter, exact, payloads};

    #[storage]
    struct Storage {}

    #[abi(embed_v0)]
    impl Router of super::IRouter<ContractState> {
        fn routes(
            self: @ContractState, input: Span<Span<felt252>>, strict: bool,
        ) -> Option<Array<Span<felt252>>> {
            if strict { exact(input) } else { payloads(input) }
        }

        fn skim(self: @ContractState, input: Span<felt252>) -> Option<Array<felt252>> {
            tags(input)
        }

        fn charge(self: @ContractState, input: Span<Span<felt252>>) -> Option<u64> {
            meter(input)
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{IRouterDispatcherTrait, IRouterLibraryDispatcher, packets, wallet};

    fn query(n: u32, strict: bool) {
        let contract = IRouterLibraryDispatcher { class_hash: wallet::TEST_CLASS_HASH };
        let result = contract.routes(packets(n).span(), strict).unwrap();
        assert!(result.len() == n);
        if n > 0 {
            assert!(*result.at(0) == array![0x31, 0, 0].span());
            assert!(*result.at(n - 1) == array![0x31, (n - 1).into(), 0].span());
        }
    }

    #[test]
    fn empty() {
        query(0, true);
    }

    #[test]
    fn one() {
        query(1, false);
    }

    #[test]
    fn batch() {
        query(256, false);
    }

    #[test]
    fn batch_exact() {
        query(256, true);
    }

    #[test]
    fn alerts() {
        let contract = IRouterLibraryDispatcher { class_hash: wallet::TEST_CLASS_HASH };
        let short = array![array![3, 8, 9].span()].span();
        let long = array![array![1, 8, 9].span()].span();
        let huge = array![array![-1, 8, 9].span()].span();
        assert!(contract.routes(short, false).is_none());
        assert!(contract.routes(long, true).is_none());
        assert!(contract.routes(long, false).unwrap() == array![array![8].span()]);
        assert!(contract.routes(huge, true).is_none());
        assert!(contract.charge(short).is_none());
        assert!(contract.skim(array![1, 1].span()).is_none());
    }

    #[test]
    fn batch_meter() {
        let contract = IRouterLibraryDispatcher { class_hash: wallet::TEST_CLASS_HASH };
        assert!(contract.charge(packets(256).span()) == Some(768));
    }

    #[test]
    fn batch_tags() {
        let contract = IRouterLibraryDispatcher { class_hash: wallet::TEST_CLASS_HASH };
        let mut data = array![];
        for i in 0_u32..256 {
            data.append(1);
            data.append(9);
            data.append(i.into());
        }
        let tags = contract.skim(data.span()).unwrap();
        assert!(tags.len() == 256);
        assert!(*tags.at(0) == 0);
        assert!(*tags.at(255) == 255);
    }
}
