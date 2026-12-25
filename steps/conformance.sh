# Ask this library, built by Stage 3, the Rust crate and safetensors-cpp about the same files, and
# judge the answers (conformance/judge.py); the verdict is printed and brought back (port.json,
# step "conformance"). Argument: the optimisation level (2).
set -eo pipefail
at="$PORT_CACHE/conformance"; mkdir -p "$at"
CINCH_SHARED_CACHE="$CINCH_STAGE3_CACHE" "$CINCH_PROJECT" --stage "$CINCH_STAGE3" --root . \
  --out "$PORT_CACHE/programs" --opt "${1:-2}" testee.cinch 2>&1 | grep -v "checked and emitted" | tail -20
CARGO_TARGET_DIR="$at/target" cargo build --release --locked --offline --quiet --manifest-path conformance/reference/Cargo.toml
clang++ -std=c++17 -O1 -w -I "$PORT_SRC/safetensors-cpp" conformance/other.cc -o "$at/other"
python3 conformance/judge.py questions "$at/questions"
ours="$PORT_CACHE/programs/testee" crate="$at/target/release/reference"
echo "seconds: this library, the crate, safetensors-cpp"
TIMEFORMAT=%U
time "$ours" read "$at/questions" > "$at/ours.txt"
time "$crate" read "$at/questions" > "$at/crate.txt"
time "$at/other" "$at/questions" > "$at/other.txt" 2> "$at/other.err"
"$ours" write "$at/questions" > "$at/ours.files"
"$crate" write "$at/questions" > "$at/crate.files"
python3 conformance/judge.py judge "$at/questions" "$at/ours.txt" "$at/crate.txt" "$at/other.txt" \
  "$at/ours.files" "$at/crate.files" "$PORT_OUT/result.json" | tee "$PORT_OUT/verdict.txt"
