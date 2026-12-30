#!/usr/bin/env bash
# Provide the extracted PQC Lifecycle project root and a new output directory.
set -euo pipefail
umask 077
ulimit -c 0
base=$(cd "$(dirname "$0")" && pwd)
project=$(realpath "$1")
mkdir "$2"
out=$(realpath "$2")
cd "$project"
export GRADLE=jdk
export PATH="$JAVA_HOME/bin:$PATH"
if [[ -n "${OPENSSL_ROOT_DIR:-}" ]]; then
  export PATH="$OPENSSL_ROOT_DIR/bin:$PATH"
  export LD_LIBRARY_PATH="$OPENSSL_ROOT_DIR/lib:$OPENSSL_ROOT_DIR/lib64:${LD_LIBRARY_PATH:-}"
fi
bash run.sh test >"$out/build.txt" 2>&1
bash scripts/lab.sh compile
cp="build/lab:build/classes/java/main:.deps/bcprov-jdk18on-1.87.jar"
javac -Xlint:all -Werror -cp "$cp" -d build/lab "$base/PressureStudy.java"
{ java -version 2>&1; openssl version; gcc -dumpfullversion; uname -smr; nproc; grep -m1 'model name' /proc/cpuinfo; sha256sum build/native/libpqc.so; } > "$out/environment.txt"
for i in $(seq 1 30); do
    name=$(printf 'process-%02d.csv' "$i")
    timeout 120 java -Xcheck:jni -XX:+UseG1GC --enable-native-access=ALL-UNNAMED -Djava.library.path=build/native -Xms128m -Xmx512m -cp "$cp" lab.pqc.PressureStudy "$i" > "$out/$name.partial" 2>"$out/$name.status"
    grep -q 'native slots = 0' "$out/$name.status"
    test "$(wc -l < "$out/$name.partial")" = 25
    mv "$out/$name.partial" "$out/$name"
    echo "Checked $name"
done
