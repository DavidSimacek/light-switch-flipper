# Sysbuild entry point (Zephyr's template plus one step): builds MCUboot and
# the app, then makes the UF2 files for USB installs (docs/fbl-over-ble.md).

find_package(Sysbuild REQUIRED HINTS $ENV{ZEPHYR_BASE})

project(sysbuild LANGUAGES)

# The app's own zephyr.uf2 is off (prj.conf): it would be unsigned, and
# MCUboot refuses to start it. These two are made from the signed image:
#   build/lsf-update.uf2  signed app only, for a USB update over MCUboot
#   build/lsf-full.uf2    MCUboot + signed app, for the first install and
#                         for recovery
ExternalProject_Get_property(${DEFAULT_IMAGE} BINARY_DIR)
set(app_dir ${BINARY_DIR})
ExternalProject_Get_property(mcuboot BINARY_DIR)
set(boot_dir ${BINARY_DIR})

add_custom_target(fbl_uf2 ALL
  COMMAND ${PYTHON_EXECUTABLE} ${APP_DIR}/tools/fbl_uf2.py
          --uf2conv ${ZEPHYR_BASE}/scripts/build/uf2conv.py
          --family 0xADA52840
          --boot ${boot_dir}/zephyr/zephyr.hex
          --app ${app_dir}/zephyr/zephyr.signed.hex
          --dts ${app_dir}/zephyr/zephyr.dts
          --out-dir ${CMAKE_BINARY_DIR}
  COMMENT "Making lsf-update.uf2 and lsf-full.uf2"
)
add_dependencies(fbl_uf2 ${DEFAULT_IMAGE} mcuboot)
