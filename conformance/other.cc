// safetensors-cpp's answers to conformance/judge.py's questions, in the words testee.cinch uses.
// It is written apart from the Rust crate, with a JSON reader of its own. Its loader leaves the
// rules about offsets to `validate_data_offsets`, so a file counts as accepted when both agree.
//
// Each file is read in a child process: one that ends by a signal prints "died", and the rest of
// the questions are still asked.
#define SAFETENSORS_CPP_IMPLEMENTATION
#include "safetensors.hh"

#include <sys/wait.h>
#include <unistd.h>

#include <cstdio>
#include <cstring>
#include <fstream>
#include <iterator>

static void hex(std::string &out, const std::string &s) {
  char two[3];
  for (unsigned char c : s) { std::snprintf(two, sizeof two, "%02x", c); out += two; }
}

static std::string answer(const uint8_t *b, size_t n) {
  safetensors::safetensors_t st;
  std::string warn, err;
  if (!safetensors::load_from_memory(b, n, "", &st, &warn, &err)) return "refused";
  if (!safetensors::validate_data_offsets(st, err)) return "refused";
  std::string notes, tensors;
  for (size_t i = 0; i < st.metadata.size(); i++) {
    std::string v;
    st.metadata.at(i, &v);
    hex(notes, st.metadata.keys()[i]); notes += "="; hex(notes, v); notes += ";";
  }
  for (size_t i = 0; i < st.tensors.size(); i++) {
    safetensors::tensor_t t;
    st.tensors.at(i, &t);
    hex(tensors, st.tensors.keys()[i]);
    tensors += ":" + safetensors::get_dtype_str(t.dtype) + ":";
    for (size_t d = 0; d < t.shape.size(); d++) tensors += (d ? "," : "") + std::to_string(t.shape[d]);
    tensors += ":" + std::to_string(t.data_offsets[0]) + ":" + std::to_string(t.data_offsets[1]) + ";";
  }
  return "ok " + std::to_string(8 + st.header_size) + " " + (notes.empty() ? "-" : notes) + " " +
         (tensors.empty() ? "-" : tensors);
}

int main(int, char **argv) {
  std::ifstream in(argv[1], std::ios::binary);
  std::vector<uint8_t> q((std::istreambuf_iterator<char>(in)), {});
  for (size_t i = 0; i < q.size();) {
    uint64_t n;
    std::memcpy(&n, &q[i], 8);
    std::fflush(stdout);
    pid_t child = fork();
    if (child == 0) {
      alarm(10);
      std::puts(answer(q.data() + i + 8, n).c_str());
      std::fflush(stdout);
      _exit(0);
    }
    int status = 0;
    waitpid(child, &status, 0);
    if (!WIFEXITED(status) || WEXITSTATUS(status) != 0) std::puts("died");
    i += 8 + n;
  }
}
