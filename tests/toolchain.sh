#!/bin/sh
# SPDX-License-Identifier: (Apache-2.0 OR MIT)
#
# Usage: tests/toolchain.sh STORE
#
# Test the final GCC, glibc and binutils, without anything from the host in PATH.
set -eu
store=$(cd "$1" && pwd)
prefix() { set -- "$store"/linux-*/"$1"-[0-9]*; echo "$1"; }
gcc=$(prefix gcc) glibc=$(prefix glibc) dash=$(prefix dash) coreutils=$(prefix coreutils-boot)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
clean() { env -i PATH=/nonexistent "$@"; }
expect() { [ "$1" = "$2" ] || { printf 'expected: %s\nactual:   %s\n' "$2" "$1" >&2; exit 1; }; }

cat > a.cc <<'EOF'
#include <expected>
#include <print>
#include <stdexcept>
#include <string>
#include <thread>
std::expected<int, std::string> f(int x) { if (x > 2) return std::unexpected("big"); return x; }
int main() {
  int sum = 0;
  std::thread t([&] { for (int i = 1; i < 5; i++) sum += i; });
  t.join();
  try { throw std::runtime_error("caught"); }
  catch (std::exception &e) { std::println("{} {} {}", sum, f(3).error(), e.what()); }
}
EOF
clean "$gcc/bin/g++" -std=c++23 -O2 a.cc -o a
expect "$(clean ./a)" "10 big caught"
clean "$gcc/bin/g++" -std=c++23 -O2 -flto a.cc -o a-lto
expect "$(clean ./a-lto)" "10 big caught"

echo 'int lib(int x) { return x + 1; }' > lib.c
cat > b.c <<'EOF'
#include <stdio.h>
int lib(int);
int main(void) { printf("%d\n", lib(1)); return 0; }
EOF
clean "$gcc/bin/gcc" -shared -fPIC lib.c -o lib.so
clean "$gcc/bin/gcc" b.c ./lib.so -o b
expect "$(clean ./b)" 2
clean "$gcc/bin/gcc" -static b.c lib.c -o b-static
expect "$(clean ./b-static)" 2

# All libraries are from the store, for programs and for the compiler itself
for exe in ./a "$(clean "$gcc/bin/gcc" -print-prog-name=cc1plus)"; do
  clean "$glibc/bin/ldd" "$exe" > libs
  grep -q "$glibc/lib/libc.so.6" libs
  if grep '/' libs | grep -v "$store/"; then echo "$exe uses libraries of the host" >&2; exit 1; fi
done

# Functions of glibc that run a shell use dash
cat > s.c <<'EOF'
#include <stdio.h>
#include <stdlib.h>
#include <wordexp.h>
#define COMMAND "$READLINK /proc/$$/exe; :"
int main(void) {
  char line[4096];
  wordexp_t words;
  FILE *p = popen(COMMAND, "r");
  if (system(COMMAND) || !p || !fgets(line, sizeof line, p) || pclose(p)) return 1;
  fputs(line, stdout);
  if (wordexp("$(" COMMAND ")", &words, 0)) return 1;
  puts(words.we_wordv[0]);
  return 0;
}
EOF
clean "$gcc/bin/gcc" s.c -o s
shell=$(readlink -f "$dash/bin/sh")
expect "$(env -i READLINK="$coreutils/bin/readlink" ./s)" "$shell
$shell
$shell"
echo "ok"
