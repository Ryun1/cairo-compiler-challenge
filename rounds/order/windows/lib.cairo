#[derive(Copy, Drop, Serde)]
pub struct Booking {
    start: u64,
    requested: u64,
    expires: u64,
    stop: u64,
}

#[starknet::interface]
pub trait ICalendar<T> {
    fn accept(ref self: T, requests: Span<Booking>) -> u32;
    fn count(self: @T) -> u32;
}

#[starknet::contract]
mod calendar {
    use starknet::storage::{StoragePointerReadAccess, StoragePointerWriteAccess};
    use super::Booking;

    #[storage]
    struct Storage {
        accepted: u32,
    }

    fn reserve(start: u64, stop: u64, requested: u64) -> u32 {
        assert!(start < stop, "invalid window");
        assert!(requested < stop, "closed");
        assert!(requested >= start, "early");
        1
    }

    #[abi(embed_v0)]
    impl Calendar of super::ICalendar<ContractState> {
        fn accept(ref self: ContractState, requests: Span<Booking>) -> u32 {
            let mut count = self.accepted.read();
            for request in requests {
                let Booking { start, requested, expires, stop } = *request;
                if start > requested || requested >= expires || expires > stop {
                    continue;
                }
                count += reserve(start, stop, requested);
            }
            self.accepted.write(count);
            count
        }

        fn count(self: @ContractState) -> u32 {
            self.accepted.read()
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Booking, ICalendarDispatcherTrait, ICalendarLibraryDispatcher, calendar};

    fn run(n: u32) {
        let cal = ICalendarLibraryDispatcher { class_hash: calendar::TEST_CLASS_HASH };
        let good = Booking { start: 3, requested: 4, expires: 7, stop: 7 };
        let early = Booking { start: 3, requested: 2, expires: 7, stop: 8 };
        let late = Booking { start: 3, requested: 7, expires: 7, stop: 8 };
        let expired = Booking { start: 3, requested: 4, expires: 7, stop: 6 };
        assert!(cal.accept(array![early, good, late, expired].span()) == 1);
        let mut requests = array![];
        for i in 0..n {
            let start: u64 = i.into();
            requests.append(Booking { start, requested: start + 2, expires: start + 3, stop: 1024 });
        }
        assert!(cal.accept(requests.span()) == 1 + n);
        assert!(cal.count() == 1 + n);
    }

    #[test]
    fn empty() {
        run(0);
    }

    #[test]
    fn one() {
        run(1);
    }

    #[test]
    fn batch() {
        run(64);
    }

    #[test]
    fn large() {
        run(256);
    }

    #[test]
    fn single() {
        let cal = ICalendarLibraryDispatcher { class_hash: calendar::TEST_CLASS_HASH };
        let edge = Booking { start: 1, requested: 1, expires: 2, stop: 2 };
        assert!(cal.accept(array![edge].span()) == 1);
        assert!(cal.count() == 1);
    }
}
