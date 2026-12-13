// The replay driver prepends the source types and Sierra capability
// constant verbatim and puts the unmodified schedule.rs alongside.
mod schedule;

use std::io::{self, BufRead};
use schedule::{Update, schedule};

fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut inputs = line.split_whitespace();
        let max = inputs.next().unwrap().parse().unwrap();
        let mut steps = Vec::new();
        while let Some(tag) = inputs.next() {
            let op = match tag {
                "0" => Operation::Sub,
                "1" => Operation::Add,
                _ => panic!("unexpected movement"),
            };
            let lo = inputs.next().unwrap().parse().unwrap();
            let hi = inputs.next().unwrap().parse().unwrap();
            steps.push(Update { op, amount: Signed { lo, hi } });
        }
        let selections = schedule(&steps, max, Target::SIERRA).unwrap_or_default();
        let mut row = String::new();
        for (start, end) in selections {
            row.push_str(&format!("{start} {end} "));
        }
        println!("{}", row.trim_end());
    }
}
