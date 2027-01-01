#pragma once
#include <stdio.h>
#include <string>
#include <stdint.h>
#ifndef ESP_OK
typedef int esp_err_t;
#define ESP_OK 0
#define ESP_FAIL (-1)
#endif
struct esp_partition_t { size_t size; }; typedef int esp_ota_handle_t; enum esp_ota_img_states_t { ESP_OTA_IMG_PENDING_VERIFY, ESP_OTA_IMG_VALID };
#define OTA_WITH_SEQUENTIAL_WRITES 0
struct FakeOta { std::string data; bool boot = false, kept = false; esp_partition_t part = {0x330000}; }; inline FakeOta ota_;
inline const esp_partition_t *esp_ota_get_next_update_partition(void *) { return &ota_.part; } inline const esp_partition_t *esp_ota_get_running_partition() { return &ota_.part; }
inline int esp_ota_begin(const esp_partition_t *, int, esp_ota_handle_t *) { ota_.data.clear(); return 0; }
inline int esp_ota_write(int, const void *p, size_t n) { ota_.data.append((const char *)p, n); return 0; }
inline int esp_ota_abort(int) { ota_.data.clear(); return 0; }
inline int esp_ota_end(int) { return ota_.data.find("DAMAGED") == std::string::npos ? 0 : -1; }
inline int esp_ota_set_boot_partition(const esp_partition_t *) { ota_.boot = true; printf("UPDATED %zu bytes\n", ota_.data.size()); return 0; }
inline int esp_ota_get_state_partition(const esp_partition_t *, esp_ota_img_states_t *s) { *s = ESP_OTA_IMG_PENDING_VERIFY; return 0; }
inline int esp_ota_mark_app_valid_cancel_rollback() { ota_.kept = true; puts("UPDATE KEPT"); return 0; }
