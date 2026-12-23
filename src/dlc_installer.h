#pragma once

#include <filesystem>
#include <string>

namespace rex::kernel {
class TitleRuntime;
}

struct Sw2DlcReport {
  bool success = false;
  std::string message;
};

// Installs every STFS package below root into the content folder of the loaded
// title. Packages that are already installed are left as they are.
Sw2DlcReport sw2_install_dlc(rex::kernel::TitleRuntime& title, const std::filesystem::path& root);
