//! The Rust crate's answers to conformance/judge.py's questions, in the words testee.cinch uses.
//! `read QUESTIONS` prints a line for each file; `write QUESTIONS` writes each accepted file again
//! with the crate's `serialize`.
use safetensors::{SafeTensors, serialize};
use std::io::Write;

fn hex(s: &str) -> String {
    s.bytes().map(|b| format!("{b:02x}")).collect()
}

fn answer(b: &[u8]) -> String {
    let (n, meta) = match SafeTensors::read_metadata(b) {
        Err(_) => return "refused".into(),
        Ok(got) => got,
    };
    let notes: String = meta.metadata().iter().flatten().map(|(k, v)| format!("{}={};", hex(k), hex(v))).collect();
    let tensors: String = meta
        .offset_keys()
        .iter()
        .map(|k| {
            let t = meta.info(k).unwrap();
            let dims: Vec<String> = t.shape.iter().map(|d| d.to_string()).collect();
            format!("{}:{}:{}:{}:{};", hex(k), t.dtype, dims.join(","), t.data_offsets.0, t.data_offsets.1)
        })
        .collect();
    let dash = |s: String| if s.is_empty() { "-".into() } else { s };
    format!("ok {} {} {}", n + 8, dash(notes), dash(tensors))
}

fn again(b: &[u8]) -> Vec<u8> {
    let Ok(file) = SafeTensors::deserialize(b) else { return Vec::new() };
    let (_, meta) = SafeTensors::read_metadata(b).unwrap();
    serialize(file.tensors(), meta.metadata().clone()).unwrap_or_default()
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let questions = std::fs::read(&args[2]).unwrap();
    let mut out = std::io::BufWriter::new(std::io::stdout().lock());
    let mut rest = &questions[..];
    while !rest.is_empty() {
        let n = u64::from_le_bytes(rest[..8].try_into().unwrap()) as usize;
        let one = &rest[8..8 + n];
        rest = &rest[8 + n..];
        if args[1] == "write" {
            let w = again(one);
            out.write_all(&(w.len() as u64).to_le_bytes()).unwrap();
            out.write_all(&w).unwrap();
        } else {
            writeln!(out, "{}", answer(one)).unwrap();
        }
    }
}
