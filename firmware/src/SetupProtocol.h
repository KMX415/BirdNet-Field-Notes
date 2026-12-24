#pragma once

#include <stddef.h>
#include <stdint.h>
#include <string.h>

namespace fieldnotes {

// One NVS blob keeps the network and station together across power loss.
struct Profile {
  char host[254];
  char port[6];
  char ssid[33];
  char password[65];
};

inline bool validHost(const char *host) {
  size_t length = strlen(host);
  if (!length || length > 253) return false;
  bool numeric = true;
  size_t label = 0;
  for (size_t i = 0; i < length; ++i) {
    char c = host[i];
    if (c == '.') {
      if (!label || host[i - 1] == '-') return false;
      label = 0;
      continue;
    }
    if (c < '0' || c > '9') {
      numeric = false;
      if (!(c >= 'a' && c <= 'z') && !(c >= 'A' && c <= 'Z') &&
          !(c == '-' && label)) return false;
    }
    if (++label > 63) return false;
  }
  if (!label || host[length - 1] == '-') return false;
  if (!numeric) return true;
  int octets = 1, value = 0, digits = 0;
  for (const char *p = host; *p; ++p) {
    if (*p == '.') {
      ++octets;
      value = digits = 0;
    } else {
      if (digits && !value) return false;
      value = 10 * value + (*p - '0');
      if (++digits > 3 || value > 255) return false;
    }
  }
  return octets == 4;
}

inline bool validPort(const char *port) {
  int value = 0;
  for (const char *p = port; *p; ++p) {
    if (*p < '0' || *p > '9' || p - port >= 5) return false;
    value = value * 10 + (*p - '0');
  }
  return value >= 1 && value <= 65535;
}

inline int nibble(char c) {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  return -1;
}

template<size_t N>
bool decode(const char *src, char (&dest)[N]) {
  size_t n = 0;
  while (*src) {
    int hi = nibble(src[0]), lo = nibble(src[1]);
    if (hi < 0 || lo < 0 || n >= N - 1) return false;
    char c = (hi << 4) | lo;
    if (!c || c == '\r' || c == '\n' || c == '\t') return false;
    dest[n++] = c;
    src += 2;
  }
  dest[n] = 0;
  return n > 0;
}

// Parse in-place. Reject extra fields and never echo any input.
inline bool parseSetup(char *line, Profile &out) {
  if (strncmp(line, "SETUP1 ", 7)) return false;
  char *host = line + 7;
  char *port = strchr(host, ' ');
  if (!port) return false;
  *port++ = 0;
  char *ssid = strchr(port, ' ');
  if (!ssid) return false;
  *ssid++ = 0;
  char *password = strchr(ssid, ' ');
  if (!password) return false;
  *password++ = 0;
  if (!decode(host, out.host) || !validHost(out.host) || !validPort(port) ||
      !decode(ssid, out.ssid)) return false;
  strcpy(out.port, port);
  out.password[0] = 0;
  return !strcmp(password, "-") || decode(password, out.password);
}

}  // namespace fieldnotes
