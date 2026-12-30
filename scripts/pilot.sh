#!/usr/bin/env bash
# Run from a tested build. Each condition gets its own JVM.
set -euo pipefail
umask 077
ulimit -c 0
cd "$(dirname "$0")/.."
: "${JAVA_HOME:?Set JAVA_HOME to your JDK 25 directory}"
export PATH="$JAVA_HOME/bin:$PATH"
bash scripts/deps.sh
python3 scripts/test_trace.py
base=$PWD
[[ -f build/classes/java/main/lab/pqc/Pilot.class && -f build/native/libpqc.so ]] || {
    echo "Run ./scripts/test.sh first" >&2; exit 1;
}
mkdir -p build/pilots
out=$(mktemp -d "$base/build/pilots/run.XXXXXXXX")
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
echo "Pilot directory: $out"
{
    uname -smr
    java -version 2>&1
    openssl version
    cmake --version | head -1
    gcc -dumpfullversion
    python3 --version
    sha256sum build/native/libpqc.so .deps/*.jar
    find src/main native scripts -type f ! -path '*/__pycache__/*' -print0 | sort -z | xargs -0 sha256sum
} > "$out/manifest.txt"
cd "$work"
mkdir test-fixtures
for algorithm in ML-DSA-65 ML-KEM-768; do
    openssl genpkey -provider default -algorithm "$algorithm" -outform DER -out "test-fixtures/$algorithm.der"
done
for origin in GENERATE IMPORT; do
    for alg in SIGN KEM; do
        for backend in MANAGED BYTES HANDLE; do
            id="${origin}_${alg}_${backend}"
            echo "$id"
            timeout 90 java --enable-native-access=ALL-UNNAMED -Xms1g -Xmx1g -XX:+UseG1GC \
                "-Xlog:gc:file=$out/$id.gc.log" "-Djava.library.path=$base/build/native" \
                -cp "$base/build/classes/java/main:$base/.deps/bcprov-jdk18on-1.87.jar" \
                lab.pqc.Pilot "$backend" "$alg" "$origin" > "$out/$id.csv" 2> "$out/$id.status"
            python3 "$base/scripts/check_trace.py" "$out/$id.csv" "$backend" 100
        done
    done
done
echo "12 traces validated. This is a functional pilot only." | tee "$out/COMPLETE"
