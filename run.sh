#!/usr/bin/env bash
set -euo pipefail
umask 077
ulimit -c 0
cd "$(dirname "$0")"
mode=${1:-quick}
if [[ -x "$HOME/.pqc-tools/bin/python3" && -z "${VIRTUAL_ENV:-}" ]]; then
  export PATH="$HOME/.pqc-tools/bin:$PATH"
fi
if [[ -d "$HOME/pqc-dependencies/openssl-install" ]]; then
  export OPENSSL_ROOT_DIR="${OPENSSL_ROOT_DIR:-$HOME/pqc-dependencies/openssl-install}"
fi
if [[ -n "${OPENSSL_ROOT_DIR:-}" ]]; then
  export PATH="$OPENSSL_ROOT_DIR/bin:$PATH"
  export LD_LIBRARY_PATH="$OPENSSL_ROOT_DIR/lib:$OPENSSL_ROOT_DIR/lib64${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
  export PKG_CONFIG_PATH="$OPENSSL_ROOT_DIR/lib/pkgconfig:$OPENSSL_ROOT_DIR/lib64/pkgconfig${PKG_CONFIG_PATH:+:$PKG_CONFIG_PATH}"
fi
if [[ $mode == present ]]; then
  echo "Open $PWD/panel/Panel.html"
  exit
fi
if [[ $mode == replay ]]; then
  exec python3 scripts/panel_report.py evidence/sessions evidence/rotations.csv build/reconstructed
fi
if [[ $mode == verify ]]; then exec python3 scripts/verify_release.py; fi
if [[ $mode == demo ]]; then
  echo "Open $PWD/demo.html in your browser"
  exit 0
fi
if [[ $mode == report ]]; then
  python3 scripts/analyze.py "${2:-evidence/qualification}" --out build/replay "${@:3}"
  exit 0
fi
if [[ $mode == status ]]; then
  python3 scripts/campaign.py "${2:?Provide the study directory}/data" --status
  exit 0
fi
case "$mode" in
  test|quick|full|repeat|live|resume|check|all|panel|study|replay|present) ;;
  *) echo 'Usage: bash run.sh [verify|test|live|demo|check|all|panel|study|replay|present|quick|full [blocks]|resume DIR|status DIR|repeat|report [folder]]'; exit 2;;
esac
export JAVA_HOME="${JAVA_HOME:-$(dirname "$(dirname "$(readlink -f "$(command -v javac)")")")}"
export PATH="$JAVA_HOME/bin:$PATH"
# Allow an explicit GRADLE path. With no local Gradle use JDK tools to avoid a wrapper download.
if [[ -z "${GRADLE:-}" && -x "$HOME/pqc-dependencies/gradle-9.1.0/bin/gradle" ]]; then
  export GRADLE="$HOME/pqc-dependencies/gradle-9.1.0/bin/gradle"
fi
export GRADLE="${GRADLE:-jdk}"
if [[ "$mode" != test && "$mode" != live && "$mode" != panel ]]; then
  python3 -c 'import numpy, pandas' || { echo 'Install with python3 -m pip install -r requirements.txt in your venv'; exit 1; }
fi
mkdir -p build
exec 9>build/study.lock
flock -n 9 || { echo "Another study or build is active"; exit 1; }
if [[ "$mode" == resume ]]; then
  bash scripts/deps.sh
  exec python3 scripts/campaign.py "${2:?Provide the study directory}/data" --resume
fi
bash scripts/test.sh
if [[ $mode == panel ]]; then
  (cd panel && test -s Panel.html)
  bash scripts/lab.sh compile
  exec python3 scripts/show.py "${2:-8765}"
fi
[[ "$mode" != test ]] || exit 0
if [[ "$mode" == live ]]; then exec python3 scripts/live.py; fi
python3 scripts/test_analysis.py
python3 scripts/test_evidence.py
python3 scripts/test_handoff.py
python3 scripts/test_campaign.py >/dev/null
python3 scripts/test_panel.py
if [[ $mode == study ]]; then
  out="$(mktemp -d "$PWD/build/panel.XXXXXXXX")"
  echo "Artifacts: $out"
  bash scripts/faults.sh
  bash scripts/lab.sh budget
  python3 scripts/panel_study.py "$out/sessions" "${2:-30}"
  bash scripts/lab.sh rotate "$out/sessions/calibration.csv" 250 0 > "$out/rotations.csv"
  bash scripts/lab.sh capacity 30 > "$out/capacity.csv"
  python3 scripts/panel_report.py "$out/sessions" "$out/rotations.csv" "$out/report"
  echo "Validated" > "$out/FINISHED"
  exit
fi
if [[ $mode == check || $mode == all ]]; then
  bash scripts/faults.sh
  bash scripts/lab.sh budget
  python3 scripts/live.py
  bash scripts/lab.sh rotate evidence/sessions/calibration.csv 6 0 > build/check-rotation.csv
  bash scripts/lab.sh capacity 1 > build/check-capacity.csv
  bash scripts/pilot.sh
  python3 scripts/verify_release.py
  echo 'Checks complete.'
  [[ $mode == all ]] || exit 0
  mode=full
fi
out="$(mktemp -d "$PWD/build/study.XXXXXXXX")"
echo "Artifacts: $out"
if [[ $mode == full ]]; then
  exec python3 scripts/campaign.py "$out/data" --blocks "${2:-30}"
elif [[ $mode == repeat ]]; then
  python3 scripts/repeat.py "$out/repeat"
  python3 scripts/analyze.py evidence/qualification --repeat "$out/repeat" --out "$out/report" --repeat-only
else
  python3 scripts/study.py "$out/data"
  python3 scripts/analyze.py "$out/data" --out "$out/report"
fi
