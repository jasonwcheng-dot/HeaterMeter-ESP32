// The part of the ESP32's web server that HeaterMeter uses, on a PC's network.
#pragma once
#include <stdint.h>
#include <stddef.h>
#include <string>
#include <map>
#include <vector>
typedef int esp_err_t;
#define ESP_OK 0
#define ESP_FAIL (-1)
enum httpd_method_t { HTTP_GET, HTTP_POST };
enum httpd_err_code_t { HTTPD_404_NOT_FOUND };
#define HTTPD_RESP_USE_STRLEN (-1)
#define HTTPD_SOCK_ERR_TIMEOUT (-3)
struct httpd_req_t { const char *uri; size_t content_len; int fd; size_t left; std::string rest, status, type; std::map<std::string, std::string> in; std::vector<std::string> out; bool begun, done, head; };
struct httpd_uri_t { const char *uri; httpd_method_t method; esp_err_t (*handler)(httpd_req_t *); void *user_ctx; };
struct httpd_config_t { int core_id; size_t stack_size; int max_uri_handlers, max_open_sockets; bool lru_purge_enable; size_t max_uri_len, max_req_hdr_len; };
#define HTTPD_DEFAULT_CONFIG() {}
typedef void *httpd_handle_t;
esp_err_t httpd_start(httpd_handle_t *, const httpd_config_t *);
esp_err_t httpd_register_uri_handler(httpd_handle_t, const httpd_uri_t *);
esp_err_t httpd_register_err_handler(httpd_handle_t, httpd_err_code_t, esp_err_t (*)(httpd_req_t *, httpd_err_code_t));
esp_err_t httpd_resp_set_status(httpd_req_t *, const char *);
esp_err_t httpd_resp_set_type(httpd_req_t *, const char *);
esp_err_t httpd_resp_set_hdr(httpd_req_t *, const char *, const char *);
esp_err_t httpd_resp_send(httpd_req_t *, const char *, int);
esp_err_t httpd_resp_send_chunk(httpd_req_t *, const char *, int);
esp_err_t httpd_queue_work(httpd_handle_t, void (*)(void *), void *);
int httpd_req_recv(httpd_req_t *, char *, size_t);
int httpd_req_to_sockfd(httpd_req_t *);
size_t httpd_req_get_hdr_value_len(httpd_req_t *, const char *);
esp_err_t httpd_req_get_hdr_value_str(httpd_req_t *, const char *, char *, size_t);
