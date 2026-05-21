#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <unistd.h>

#include "log_collector/internal/app/app_config.hpp"
#include "log_collector/internal/app/crash_artifact.hpp"
#include "log_collector/internal/app/install_profile.hpp"
#include "log_collector/internal/app/parent_capture.hpp"
#include "log_collector/internal/app/profile_loader.hpp"
#include "log_collector/internal/app/reverse_payload.hpp"
#include "log_collector/internal/app/device_registry.hpp"
#include "log_collector/internal/app/runtime_config.hpp"
#include "log_collector/internal/app/server_handshake.hpp"
#include "log_collector/internal/app/spool.hpp"
#include "log_collector/internal/app/trigger_event.hpp"
#include "log_collector/internal/publisher_factory.hpp"

using log_collector::app::InstallProfile;
using log_collector::app::ProfileLoader;
using log_collector::app::RuntimeConfig;
using log_collector::app::TriggerEvent;

int main(int argc, char* argv[]) {
  if (argc < 2) {
    std::cerr << "usage: log-collector <trigger-file>\n";
    return 2;
  }

  const auto app_cfg = log_collector::app::AppConfigLoader::load();
  if (!app_cfg.loaded_from_path.empty()) {
    std::cerr << "app config: " << app_cfg.loaded_from_path << "\n";
  } else if (!app_cfg.error_message.empty()) {
    std::cerr << "app config: " << app_cfg.error_message << "\n";
  }

  TriggerEvent trigger;
  if (!TriggerEvent::load_from_file(argv[1], trigger)) {
    std::cerr << "invalid trigger file\n";
    return 2;
  }

  auto loaded = ProfileLoader::load();
  if (!loaded.success) {
    std::cerr << "profile load failed: " << loaded.error_message << "\n";
    return 2;
  }

  const InstallProfile& profile = loaded.profile;
  RuntimeConfig runtime = RuntimeConfig::from_environment();

  const auto device_reg = log_collector::app::ensure_device_registered(
      runtime.ingestion_url(), runtime.tenant_id(), profile);
  if (!device_reg.success) {
    std::cerr << "device register warning: " << device_reg.error_message << "\n";
  }

  log_collector::ClientContext ctx =
      log_collector::app::build_client_context(profile, trigger, runtime.tenant_id());
  if (device_reg.success && !device_reg.device_id.empty()) {
    ctx.device_id = device_reg.device_id;
  } else if (ctx.device_id.empty()) {
    std::cerr << "warning: no device_id (register failed and profile empty)\n";
  }

  const auto capture = log_collector::app::capture_parent(trigger.parent_pid);
  std::ostringstream capture_body;
  capture_body << "capture_status=" << capture.capture_status << "\n"
                 << capture.stack_text;
  if (!capture.os_logs_text.empty()) {
    capture_body << "\n--- portal_os_logs ---\n" << capture.os_logs_text;
  }
  if (!trigger.app_log_lines.empty()) {
    capture_body << "\n--- portal_app_logs ---\n";
    for (const std::string& line : trigger.app_log_lines) {
      capture_body << line << "\n";
    }
  }

  if (trigger.severity == "fatal") {
    const std::string artifact =
        log_collector::app::persist_crash_artifact(capture, trigger.error_instance_id);
    if (!artifact.empty()) {
      capture_body << "\nartifact_path=" << artifact << "\n";
    }
  }

  const auto handshake = log_collector::app::post_error_report(
      runtime.ingestion_url(), ctx, trigger, capture_body.str());

  if (!handshake.success) {
    std::cerr << "handshake failed: " << handshake.error_message << "\n";
    return 1;
  }

  if (!handshake.reverse_payload_url.empty()) {
    log_collector::app::apply_reverse_payload(handshake.reverse_payload_url, "/tmp");
  }

  if (handshake.throttle_decision == "count_only") {
    std::cout << "throttled case_id=" << handshake.case_id << "\n";
    std::remove(argv[1]);
    return 0;
  }

  auto publisher = log_collector::PublisherFactory::create(
      log_collector::PublisherFactory::Backend::Curl, runtime.ingestion_url());

  const bool has_logs =
      !capture.stack_text.empty() || !capture.os_logs_text.empty();
  if (has_logs && !handshake.case_id.empty()) {
    const auto upload =
        publisher->upload_log_batch(ctx, handshake.case_id, capture_body.str(), "raw_text",
                                    trigger.error_id);
    if (!upload.success) {
      std::cerr << "batch upload warning: " << upload.error_message << "\n";
    }
  } else if (!handshake.case_id.empty()) {
    std::cerr << "batch upload skipped: no stack or OS log capture\n";
  }

  if (trigger.severity == "fatal" && !handshake.case_id.empty()) {
    const std::string artifact_path =
        log_collector::app::spool_artifacts_directory() + "/crash-" + trigger.error_instance_id +
        ".txt";
    std::ifstream artifact_in(artifact_path);
    if (artifact_in) {
      std::ostringstream crash_body;
      crash_body << artifact_in.rdbuf();
      publisher->upload_log_batch(ctx, handshake.case_id, crash_body.str(), "crash_dump",
                                  trigger.error_id);
    }
  }

  std::cout << "case_id=" << handshake.case_id;
  if (!handshake.source_url.empty()) {
    std::cout << " source_url=" << handshake.source_url;
  }
  if (!ctx.device_id.empty()) {
    std::cout << " device_id=" << ctx.device_id;
  }
  std::cout << "\n";

  std::remove(argv[1]);
  return 0;
}
