#!/usr/bin/env bash
set -euo pipefail
umask 077
ulimit -c 0
cd "$(dirname "$0")/.."
: "${JAVA_HOME:?Set JAVA_HOME to your JDK 25 directory}"
export PATH="$JAVA_HOME/bin:$PATH"
javac -version | grep -E '^javac 25([.]|$)'
bash scripts/deps.sh
python3 scripts/test_trace.py
python3 scripts/test_study.py
cmake -S native -B build/native -DCMAKE_BUILD_TYPE=RelWithDebInfo
cmake --build build/native --parallel 3
ctest --test-dir build/native --output-on-failure
PQC_TEST_DIR=$(mktemp -d)
export PQC_TEST_DIR
trap 'rm -rf -- "$PQC_TEST_DIR"' EXIT
mkdir "$PQC_TEST_DIR/test-fixtures"
for algorithm in ML-DSA-65 ML-KEM-768; do
    openssl genpkey -provider default -algorithm "$algorithm" -outform DER \
        -out "$PQC_TEST_DIR/test-fixtures/$algorithm.der"
done
if [[ "${GRADLE:-}" == jdk ]]; then
    main="$PWD/build/classes/java/main"
    tests="$PWD/build/jdk-tests"
    mkdir -p "$main" "$tests"
    bc="$PWD/.deps/bcprov-jdk18on-1.87.jar"
    junit="$PWD/.deps/junit-platform-console-standalone-6.0.3.jar"
    javac -Xlint:all -Werror -cp "$bc" -d "$main" src/main/java/lab/pqc/*.java
    javac -Xlint:all -Werror -cp "$bc:$junit:$main" -d "$tests" src/test/java/lab/pqc/*.java
    base="$PWD"
    cd "$PQC_TEST_DIR"
    java -Xcheck:jni --enable-native-access=ALL-UNNAMED "-Djava.library.path=$base/build/native" \
        -jar "$junit" execute --class-path "$main:$tests:$bc:$base/src/test/resources" \
        --scan-class-path --fail-if-no-tests --details=summary
else
    "${GRADLE:-./gradlew}" --offline --no-daemon test "$@"
fi
