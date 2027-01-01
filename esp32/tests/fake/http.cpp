// One request at a time in one thread, like the ESP32's server. Like there, a header's text isn't copied
// until the answer is sent, more than 8 extra headers are refused, and long requests are refused.
#include <Arduino.h>
#include <WiFi.h>
#include <esp_http_server.h>
#include <poll.h>
#include <signal.h>
#include <strings.h>
#include <sys/socket.h>
#include <mutex>
#include <thread>
#include <unistd.h>
FakeWiFi WiFi; FakeNetworkManager Network; int httpPort;
static std::vector<httpd_uri_t> routes; static esp_err_t (*missing)(httpd_req_t *, httpd_err_code_t); static httpd_config_t config;
static std::map<httpd_req_t *, std::vector<std::pair<const char *, const char *>>> extra;
extern "C" time_t time(time_t *t) { timespec n; clock_gettime(CLOCK_REALTIME, &n); static const time_t power = n.tv_sec; const time_t v = getenv("NO_CLOCK") ? n.tv_sec - power + 5 : n.tv_sec; if (t) *t = v; return v; } // NO_CLOCK: the internet never told the time
static std::mutex workLock; static std::vector<std::pair<void (*)(void *), void *>> work;
esp_err_t httpd_queue_work(httpd_handle_t, void (*f)(void *), void *arg) { std::lock_guard<std::mutex> l(workLock); work.push_back({f, arg}); return 0; }
static void doWork() { std::vector<std::pair<void (*)(void *), void *>> w; { std::lock_guard<std::mutex> l(workLock); w.swap(work); } for (auto &i : w) i.first(i.second); }
static bool put(int fd, const std::string &s) { size_t at = 0; while (at < s.size()) { const ssize_t n = send(fd, s.data() + at, s.size() - at, MSG_NOSIGNAL); if (n <= 0) return false; at += n; } return true; }
static std::string head(httpd_req_t *r, const std::string &length) { std::string s = "HTTP/1.1 " + r->status + "\r\nContent-Type: " + r->type + "\r\n" + length; for (auto &h : extra[r]) s += std::string(h.first) + ": " + h.second + "\r\n"; return s + "\r\n"; }
esp_err_t httpd_register_uri_handler(httpd_handle_t, const httpd_uri_t *u) { if ((int)routes.size() >= config.max_uri_handlers) { puts("TOO MANY HANDLERS"); _Exit(1); } routes.push_back(*u); return 0; }
esp_err_t httpd_register_err_handler(httpd_handle_t, httpd_err_code_t, esp_err_t (*f)(httpd_req_t *, httpd_err_code_t)) { missing = f; return 0; }
esp_err_t httpd_resp_set_status(httpd_req_t *r, const char *s) { r->status = s; return 0; }
esp_err_t httpd_resp_set_type(httpd_req_t *r, const char *s) { r->type = s; return 0; }
esp_err_t httpd_resp_set_hdr(httpd_req_t *r, const char *k, const char *v) { if (extra[r].size() >= 8) { puts("TOO MANY HEADERS"); _Exit(1); } extra[r].push_back({k, v}); return 0; }
esp_err_t httpd_resp_send(httpd_req_t *r, const char *s, int n) {
  if (r->done) { puts("ANSWERED TWICE"); _Exit(1); } r->done = true;
  const std::string b = s ? std::string(s, n < 0 ? strlen(s) : n) : ""; return put(r->fd, head(r, "Content-Length: " + std::to_string(b.size()) + "\r\n") + b) ? 0 : -1;
}
esp_err_t httpd_resp_send_chunk(httpd_req_t *r, const char *s, int n) {
  if (r->done) { puts("ANSWERED TWICE"); _Exit(1); }
  if (!r->begun) { r->begun = true; if (!put(r->fd, head(r, "Transfer-Encoding: chunked\r\n"))) return -1; }
  const std::string b = s ? std::string(s, n < 0 ? strlen(s) : n) : ""; r->done = b.empty(); char size[16]; snprintf(size, sizeof size, "%zx\r\n", b.size()); return put(r->fd, size + b + "\r\n") ? 0 : -1;
}
int httpd_req_recv(httpd_req_t *r, char *p, size_t n) {
  n = min(n, r->left); if (!n) return 0;
  if (!r->rest.empty()) { n = min(n, r->rest.size()); memcpy(p, r->rest.data(), n); r->rest.erase(0, n); r->left -= n; return n; }
  const ssize_t got = recv(r->fd, p, n, 0); if (got <= 0) return got; r->left -= got; return got;
}
int httpd_req_to_sockfd(httpd_req_t *r) { return r->fd; }
static std::string lower(const char *s) { std::string l; for (; *s; ++s) l += tolower(*s); return l; }
size_t httpd_req_get_hdr_value_len(httpd_req_t *r, const char *k) { auto i = r->in.find(lower(k)); return i == r->in.end() ? 0 : i->second.size(); }
esp_err_t httpd_req_get_hdr_value_str(httpd_req_t *r, const char *k, char *p, size_t n) { auto i = r->in.find(lower(k)); if (i == r->in.end() || i->second.size() >= n) return -1; strcpy(p, i->second.c_str()); return 0; }

// Reads one request and answers it. False when the connection should close.
static bool serve(int fd, std::string &buf) {
  size_t end; while ((end = buf.find("\r\n\r\n")) == std::string::npos) { char b[4096]; const ssize_t n = recv(fd, b, sizeof b, 0); if (n <= 0 || buf.size() > 20000) return false; buf.append(b, n); }
  const std::string h = buf.substr(0, end + 2); const size_t a = h.find(' '), b = h.find(' ', a + 1), line = h.find("\r\n"); if (a > line || b > line) return false;
  const std::string method = h.substr(0, a), uri = h.substr(a + 1, b - a - 1); httpd_req_t r = {}; r.fd = fd; r.status = "200 OK"; r.type = "text/html"; r.uri = uri.c_str();
  if (uri.size() > min(config.max_uri_len, (decltype(config.max_uri_len))512)) { put(fd, "HTTP/1.1 414 URI Too Long\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"); return false; }
  if ( h.size() - line > config.max_req_hdr_len) { put(fd, "HTTP/1.1 431 Too long\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"); return false; }
  for (size_t p = line + 2; p < h.size();) { const size_t e = h.find("\r\n", p), c = h.find(':', p); if (c < e) r.in[lower(h.substr(p, c - p).c_str())] = h.substr(h.find_first_not_of(' ', c + 1), e - h.find_first_not_of(' ', c + 1)); p = e + 2; }
  r.left = r.content_len = r.in.count("content-length") ? strtoul(r.in["content-length"].c_str(), nullptr, 10) : 0; r.rest = buf.substr(end + 4); buf.clear();
  esp_err_t result = 0; bool found = false; const std::string path = uri.substr(0, uri.find('?'));
  for (auto &u : routes) if (path == u.uri && method == (u.method == HTTP_GET ? "GET" : "POST")) { found = true; result = u.handler(&r); break; }
  if (!found) result = missing(&r, HTTPD_404_NOT_FOUND);
  extra.erase(&r);
  if (!r.done && result == 0) { printf("NO ANSWER to %s\n", uri.c_str()); _Exit(1); }
  while (result == 0 && r.left) { char junk[1024]; if (httpd_req_recv(&r, junk, sizeof junk) <= 0) return false; } // the ESP32 also skips what wasn't read
  buf = r.rest; return result == 0;
}
int httpd_marker;
esp_err_t httpd_start(httpd_handle_t *handle, const httpd_config_t *c) {
  *handle = (httpd_handle_t)&httpd_marker; config = *c; if (!httpPort) return 0;
  const int s = socket(AF_INET, SOCK_STREAM, 0), yes = 1; setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &yes, sizeof yes);
  sockaddr_in at = {}; at.sin_family = AF_INET; at.sin_addr.s_addr = htonl(INADDR_ANY); at.sin_port = htons(httpPort); if (httpPort < 0) at.sin_port = 0;
  if (bind(s, (sockaddr *)&at, sizeof at) || listen(s, 5)) { puts("PORT IN USE"); _Exit(1); }
  socklen_t z = sizeof at; getsockname(s, (sockaddr *)&at, &z); printf("PORT %d\n", ntohs(at.sin_port)); fflush(stdout);
  std::thread([s] {
    webThread = true; std::vector<std::pair<int, std::string>> open;
    for (;;) {
      std::vector<pollfd> p = {{s, POLLIN, 0}}; for (auto &o : open) p.push_back({o.first, POLLIN, 0});
      poll(p.data(), p.size(), 20); doWork();
      for (size_t i = p.size() - 1; i > 0; --i) if (p[i].revents && !serve(open[i - 1].first, open[i - 1].second)) { close(open[i - 1].first); open.erase(open.begin() + i - 1); }
      if (p[0].revents) { if ((int)open.size() >= config.max_open_sockets) { close(open[0].first); open.erase(open.begin()); } const int fd = accept(s, nullptr, nullptr); timeval t = {5, 0}; setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &t, sizeof t); open.push_back({fd, ""}); }
    }
  }).detach();
  return 0;
}
