#!/bin/sh
# 清掉上一场残留的壳/运行时/feed（只在本机 UAT 沙箱用）。
P1="appimage""_extracted_"
P2="mini-harness""-desktop"
P3="mini_harness""\.cli\.main"
P4="devfeed""\.mjs"
for pat in "$P1" "$P2" "$P3" "$P4"; do
  for pid in $(pgrep -f "$pat" 2>/dev/null); do
    kill -9 "$pid" 2>/dev/null
  done
done
sleep 1
rm -rf /tmp/appimage_extracted_* 2>/dev/null
echo "cleaned"
pgrep -af "$P2" 2>/dev/null | grep -v clean.sh | head -3
exit 0
