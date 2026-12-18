cmake_minimum_required(VERSION 3.20.0)

find_package(Zephyr REQUIRED HINTS $ENV{ZEPHYR_BASE})
project(light_switch_flipper)

target_sources(app PRIVATE
	src/main.c
	src/servo.c
	src/serial_protocol.c
	src/config.c
	src/motion.c
	src/clock.c
	src/tz.c
	src/scheduler.c
	src/proto.c
	src/ble.c
	src/fbl.c
	src/evlog.c
	src/evlog_store.c
	src/crash.c
)

# ble.c reads the authenticated flag of stored bonds (host-internal keys.h).
target_include_directories(app PRIVATE ${ZEPHYR_BASE}/subsys/bluetooth/host)

# src/fbl.c uses the MCUmgr image API, whose header needs MCUboot's
# bootutil headers (image version and header layout).
target_link_libraries(app PRIVATE MCUBOOT_BOOTUTIL)
