#!/bin/bash
#
# Builds corebot-listen, the call listener, with its permission texts embedded.

set -euo pipefail

main() {
  cd "$(dirname "$0")"
  swiftc -O -swift-version 5 main.swift -o corebot-listen \
    -Xlinker -sectcreate -Xlinker __TEXT -Xlinker __info_plist \
    -Xlinker Info.plist
  codesign --force --sign - --identifier com.corebot.listen corebot-listen
  echo "built $(pwd)/corebot-listen"
}

main "$@"
