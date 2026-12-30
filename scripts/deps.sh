#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p .deps
cd .deps
while read -r expected path; do
    name=${path##*/}
    if [[ ! -f "$name" ]]; then
        curl --proto '=https' --fail --silent --show-error --retry 2 \
            "https://repo.maven.apache.org/maven2/$path" -o "$name.part"
        echo "$expected  $name.part" | sha256sum --check -
        mv "$name.part" "$name"
    fi
    echo "$expected  $name" | sha256sum --check -
done < ../dependencies.sha256
