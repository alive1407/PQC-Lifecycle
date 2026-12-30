#!/usr/bin/env bash
set -euo pipefail
ulimit -c 0
umask 077
cd "$(dirname "$0")/.."
cp="build/classes/java/main:.deps/bcprov-jdk18on-1.87.jar"
mkdir -p build/lab
javac -Xlint:all -Werror -cp "$cp" -d build/lab extension/lab/pqc/*.java checks/RotationLab.java checks/CapacityLab.java checks/BudgetTest.java
J=(java -Xcheck:jni --enable-native-access=ALL-UNNAMED -Djava.library.path=build/native -Xms128m -Xmx512m -cp "build/lab:$cp")
case "$1" in
  capacity) "${J[@]}" lab.pqc.CapacityLab "${2:-30}";;
  rotate) "${J[@]}" lab.pqc.RotationLab "${2:-evidence/sessions/calibration.csv}" "${3:-250}" "${4:-0}";;
  budget) "${J[@]}" lab.pqc.BudgetTest;;
  compile) ;;
  *) exit 2;;
esac
