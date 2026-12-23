#include "dlc_installer.h"

#include <rex/kernel/title_runtime.h>
#include <rex/logging/log_category.h>
#include <rex/path_settings.h>
#include <rex/string/text.h>
#include <rex/xam/content_manager.h>

#include <algorithm>
#include <array>
#include <format>
#include <fstream>
#include <string_view>
#include <system_error>

namespace {

bool IsStfsPackage(const std::filesystem::path& path) {
  std::ifstream stream(path, std::ios::binary);
  std::array<char, 4> magic{};
  if (!stream.read(magic.data(), magic.size())) return false;
  const std::string_view value(magic.data(), magic.size());
  return value == "LIVE" || value == "PIRS" || value == "CON ";
}

bool IsInstalled(rex::xam::IContentManager& manager, const std::filesystem::path& path) {
  const auto package = manager.InspectPackage(path);
  if (!package) return false;
  return std::ranges::any_of(
      manager.ListInstalledPackages(package->title_id), [&](const auto& installed) {
        return installed.info.content_type == package->content_type &&
               installed.info.content_id == package->content_id &&
               manager.HasContent(0, installed.data);
      });
}

}  // namespace

Sw2DlcReport sw2_install_dlc(rex::kernel::TitleRuntime& title, const std::filesystem::path& root) {
  std::error_code ec;
  if (!std::filesystem::is_directory(root, ec)) {
    Sw2DlcReport report{false, "DLC directory does not exist: " + rex::string::PathToUTF8(root)};
    REXLOG_ERROR("{}", report.message);
    return report;
  }

  auto& manager = title.GetContentManager();
  unsigned installed = 0;
  unsigned already_present = 0;
  unsigned failed = 0;
  unsigned candidates = 0;
  for (std::filesystem::recursive_directory_iterator it(
           root, std::filesystem::directory_options::skip_permission_denied, ec), end;
       it != end; it.increment(ec)) {
    if (ec) {
      ++failed;
      ec.clear();
      continue;
    }
    if (!it->is_regular_file(ec) || ec || !IsStfsPackage(it->path())) {
      ec.clear();
      continue;
    }

    ++candidates;
    const std::string name = rex::string::PathToUTF8(it->path());
    if (IsInstalled(manager, it->path())) {
      ++already_present;
      continue;
    }
    REXLOG_WARN("Installing DLC package: {}", name);
    if (const auto result = manager.InstallContent(it->path()); result) {
      ++installed;
    } else {
      ++failed;
      REXLOG_ERROR("DLC install failed: {}: {}", name, result.error().GetDescription());
    }
  }

  Sw2DlcReport report{
      candidates > 0 && failed == 0,
      std::format("DLC import finished. Found: {}, installed: {}, already present: {}, "
                  "failed: {}.\n\nContent directory: {}",
                  candidates, installed, already_present, failed,
                  rex::string::PathToUTF8(REX_PATHS().user_root.Get()))};
  REXLOG_WARN("{}", report.message);
  return report;
}
