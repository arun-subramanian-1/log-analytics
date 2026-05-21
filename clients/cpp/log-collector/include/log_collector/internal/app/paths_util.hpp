#pragma once

#include <string>

namespace log_collector {
namespace app {

std::string executable_directory();
std::string read_file(const std::string& path);
std::string env_or_empty(const char* name);

}  // namespace app
}  // namespace log_collector
