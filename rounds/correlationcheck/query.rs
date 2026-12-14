// Compile with the original data definitions, mode and capability constant.
mod schedule;
mod correlated;

use std::io::{self, BufRead};
use schedule::Update;
use correlated::{Change, certify};

fn main() {
    for line in io::stdin().lock().lines() {
        let s = line.unwrap();
        let mut cols = s.split_whitespace();
        let limit = cols.next().unwrap().parse().unwrap();
        let mut steps = vec![];
        while let Some(kind) = cols.next() {
            let op = match kind {
                "0" => Operation::Sub,
                "1" => Operation::Add,
                _ => unreachable!(),
            };
            let slot: usize = cols.next().unwrap().parse().unwrap();
            let lo = cols.next().unwrap().parse().unwrap();
            let hi = cols.next().unwrap().parse().unwrap();
            steps.push(Change {
                update: Update { op, amount: Signed { lo, hi } },
                key: (slot != 0).then_some(slot),
            });
        }
        match certify(&steps, limit, Target::SIERRA) {
            Some(x) => println!("{} {}", x.lo, x.hi),
            None => println!("-"),
        }
    }
}
