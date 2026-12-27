#!/usr/bin/env bash
# Runs every check of the PMU firmware that needs no board, independent parts at the same time.
#   tools/alles_pruefen.sh            contract tables, host tests, simulated PMU with the Linux service, and with the
#                                     ROS 2 packages if ROS 2 Jazzy is installed
#   tools/alles_pruefen.sh esp        additionally the ESP32 image and the emulator check (needs ESP-IDF v5.5)
#   tools/alles_pruefen.sh nur-esp    only these two
# Logs go to build/pruefung/. The exit code is 0 only if every part passed; a part without a result has failed.
set -u
cd "$(dirname "$0")/.."
FW=$PWD; REPO=$(cd ../.. && pwd); OUT=$FW/build/pruefung; mkdir -p "$OUT"; rm -f "$OUT"/*.log "$OUT"/*.rc "$OUT"/qemu_serial.txt
PARTS=()
part() { local name=$1; shift; PARTS+=("$name"); ( "$@" >"$OUT/$name.log" 2>&1; echo $? >"$OUT/$name.rc" ) & }
host() { cmake -S test_host -B build/host >/dev/null && cmake --build build/host -j4 && ctest --test-dir build/host --output-on-failure -j6; }
sim() { cmake -S sim -B build/sim >/dev/null && cmake --build build/sim -j4; }
idf() { . "${IDF_PATH:-$HOME/esp/esp-idf}/export.sh" >/dev/null || return 1
        # the generated sdkconfig keeps old values: make it new when the defaults have changed
        [ sdkconfig.defaults -nt "build/$1/sdkconfig" ] && rm -f "build/$1/sdkconfig"
        idf.py -B "build/$1" "${@:2}" build; }
esp() { idf esp32; }
qemu() {
    idf qemu -DPMU_QEMU=1 -DPMU_BENCH=1 &&                                     # with the keys of bench.c, so they compile
    (cd build/qemu && esptool.py --chip esp32s3 merge_bin -o flash.bin --fill-flash-size 8MB @flash_args) || return 1
    timeout 120 qemu-system-xtensa -nographic -machine esp32s3 -drive file=build/qemu/flash.bin,if=mtd,format=raw \
        -serial file:"$OUT/qemu_serial.txt" & local pid=$!
    for _ in $(seq 110); do grep -q "QEMU CHECK" "$OUT/qemu_serial.txt" 2>/dev/null && break; sleep 1; done
    kill $pid 2>/dev/null; tail -5 "$OUT/qemu_serial.txt"; grep -q "QEMU CHECK PASS" "$OUT/qemu_serial.txt"
}
ros() {      # package, test
    set +u; . /opt/ros/jazzy/setup.bash; cd "$REPO/src/$1/test" || return 1
    PYTHONPATH="$PYTHONPATH:$REPO/src/homemy_pmu_service:$REPO/src/homemy_pmu_bridge:$REPO/src/homemy_boot_manager" \
        ROS_DOMAIN_ID=$((RANDOM % 90 + 1)) python3.12 -m pytest -q "$2"        # Jazzy: Python 3.12
}
python3 "$REPO/tools/contracts/check_pmu_parameters.py" || exit 1
case "${1:-}" in esp|nur-esp) part esp esp; part qemu qemu;; esac
if [ "${1:-}" != nur-esp ]; then
part host host; part sim sim; part vertrag_arme_halten python3 "$REPO/tools/contracts/check_arms_hold.py"
while [ ! -f "$OUT/sim.rc" ]; do sleep 0.2; done
cd "$REPO/src/homemy_pmu_service/test"
part dienst_ohne_pmu python3 -m pytest -q test_protocol.py test_base_lock.py
for t in $(grep -o "^def test_[a-z_0-9]*" test_local_api.py | cut -c5-); do part "dienst_$t" python3 -m pytest -q "test_local_api.py::$t"; done
for t in $(grep -o "^def test_[a-z_0-9]*" test_with_simulated_pmu.py | cut -c5-); do part "dienst_$t" python3 -m pytest -q "test_with_simulated_pmu.py::$t"; done
if [ -f /opt/ros/jazzy/setup.bash ]; then
for f in homemy_pmu_bridge/test_convert.py homemy_pmu_bridge/test_api_client.py homemy_pmu_bridge/test_bridge_with_sim.py homemy_boot_manager/test_core.py homemy_boot_manager/test_lifecycle_bridge.py; do part "ros_$(basename "$f" .py)" ros "${f%/*}" "${f#*/}"; done
for t in $(grep -o "^def test_[a-z_0-9]*" "$REPO/src/homemy_boot_manager/test/test_chain.py" | cut -c5-); do part "ros_$t" ros homemy_boot_manager "test_chain.py::$t"; done
fi
fi
wait
bad=0
for n in "${PARTS[@]}"; do r=$(cat "$OUT/$n.rc" 2>/dev/null || echo fehlt); [ "$r" = 0 ] && echo "ok      $n: $(grep -E 'passed|tests passed|QEMU CHECK|binary size' "$OUT/$n.log" | tail -1)" || {
    bad=1; echo "FEHLER  $n (build/pruefung/$n.log)"
    [ -z "${CI:-}" ] || { echo "::group::$n"; tail -n 80 "$OUT/$n.log"; echo "::endgroup::"; }; }; done      # on GitHub: nobody can open the file there
exit $bad
