#!/usr/bin/env bash
# The fault hook is never compiled into the diagnostic or timing target.
set -euo pipefail
umask 077
ulimit -c 0
cd "$(dirname "$0")/.."
: "${JAVA_HOME:?Set JAVA_HOME to a JDK 25 directory}"
root=$PWD
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
cflags=()
if [[ -n "${OPENSSL_ROOT_DIR:-}" ]]; then
  cflags+=("-I$OPENSSL_ROOT_DIR/include" "-L$OPENSSL_ROOT_DIR/lib64" "-L$OPENSSL_ROOT_DIR/lib")
fi
gcc -std=gnu17 -O2 -fPIC -shared -Wall -Wextra -Werror -pthread \
    -I"$JAVA_HOME/include" -I"$JAVA_HOME/include/linux" "${cflags[@]}" \
    checks/fault_bridge.c native/registry.c -lcrypto -o "$tmp/libpqc.so"
cp="$root/build/classes/java/main:$root/.deps/bcprov-jdk18on-1.87.jar"
javac -Xlint:all -Werror -cp "$cp" -d "$tmp" checks/FaultCheck.java
cd "$tmp"
mkdir test-fixtures
for algorithm in ML-DSA-65 ML-KEM-768; do
    openssl genpkey -provider default -algorithm "$algorithm" -outform DER -out "test-fixtures/$algorithm.der"
done
timeout 60 java -Xcheck:jni --enable-native-access=ALL-UNNAMED "-Djava.library.path=$tmp" \
    -cp "$tmp:$cp" lab.pqc.FaultCheck
