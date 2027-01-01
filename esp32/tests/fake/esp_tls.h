// Every connection goes to one test server on this PC, set by the ALERT_PORT variable. There is no real
// encryption: a line says where the firmware meant to connect, and another where encryption starts.
#pragma once
#include <arpa/inet.h>
#include <netinet/in.h>
#include <string>
#include <sys/socket.h>
#include <unistd.h>
typedef int esp_err_t;
#ifndef ESP_OK
#define ESP_OK 0
#endif
enum esp_tls_conn_state_t { ESP_TLS_INIT, ESP_TLS_CONNECTING, ESP_TLS_HANDSHAKE, ESP_TLS_FAIL, ESP_TLS_DONE };
struct esp_tls_cfg_t { int timeout_ms; bool is_plain_tcp; int (*crt_bundle_attach)(void *); };
struct esp_tls_t { int fd = -1; esp_tls_conn_state_t state = ESP_TLS_INIT; };
inline esp_tls_t *esp_tls_init() { return new esp_tls_t; }
inline int esp_tls_conn_destroy(esp_tls_t *t) { if (t->fd >= 0) close(t->fd); delete t; return 0; }
inline esp_err_t esp_tls_set_conn_state(esp_tls_t *t, esp_tls_conn_state_t s) { t->state = s; return ESP_OK; }
inline ssize_t esp_tls_conn_write(esp_tls_t *t, const void *p, size_t n) { return send(t->fd, p, n, MSG_NOSIGNAL); }
inline ssize_t esp_tls_conn_read(esp_tls_t *t, void *p, size_t n) { return recv(t->fd, p, n, 0); }
inline int esp_tls_conn_new_sync(const char *host, int length, int port, const esp_tls_cfg_t *c, esp_tls_t *t) {
  const std::string h(host, length); const bool secure = !c->is_plain_tcp;
  if (secure && !c->crt_bundle_attach) { puts("CERTIFICATE NOT CHECKED"); _Exit(1); }
  if (t->state == ESP_TLS_CONNECTING) { const std::string s = "TLS " + h + "\n"; return esp_tls_conn_write(t, s.data(), s.size()) > 0 ? 1 : -1; }
  const char *to = getenv("ALERT_PORT"); if (!to) return -1;
  sockaddr_in a = {}; a.sin_family = AF_INET; a.sin_addr.s_addr = htonl(INADDR_LOOPBACK); a.sin_port = htons(atoi(to));
  t->fd = socket(AF_INET, SOCK_STREAM, 0); timeval w = {3, 0}; setsockopt(t->fd, SOL_SOCKET, SO_RCVTIMEO, &w, sizeof w);
  if (connect(t->fd, (sockaddr *)&a, sizeof a)) return -1;
  const std::string s = "CONNECT " + h + " " + std::to_string(port) + (secure ? " tls\n" : " plain\n"); return esp_tls_conn_write(t, s.data(), s.size()) > 0 ? 1 : -1;
}
