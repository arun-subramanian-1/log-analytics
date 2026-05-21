#pragma once

#include <string>
#include <vector>

namespace log_collector {
namespace app {

/** Verify Ed25519 signature over message bytes. public_key must be 32 bytes. */
bool ed25519_verify(const std::vector<unsigned char>& public_key,
                    const std::string& message,
                    const std::vector<unsigned char>& signature);

/** Parse hex string (64 or 128 chars) into bytes; returns empty on failure. */
std::vector<unsigned char> hex_decode(const std::string& hex);

}  // namespace app
}  // namespace log_collector
