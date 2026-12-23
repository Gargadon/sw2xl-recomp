#include "dlc_installer.h"

#include <rex/app/app.h>
#include <rex/exit_code.h>
#include <rex/kernel/title_paths.h>
#include <rex/kernel/title_runtime.h>
#include <rex/path_settings.h>
#include <rex/settings_registry.h>
#include <rex/string/text.h>

#include <array>
#include <filesystem>
#include <iostream>
#include <span>
#include <string>
#include <string_view>

namespace {

// Runs the SDK without a window, input, audio or graphics driver.
class InstallerApp : public rex::app::App {
 public:
  InstallerApp() : App("sw2_install_dlc") {}

  std::filesystem::path user_root;

 protected:
  rex::Result<void> OnConfigure(rex::SettingsRegistry& settings) override {
    constexpr auto kLayer = rex::SettingLayer::kTitle;
    for (const std::string_view name : {"ui.driver", "hid.drivers", "apu.driver", "gpu.driver"}) {
      REX_TRY_VOID(settings.SetText(kLayer, name, "none"));
    }
    REX_TRY_VOID(settings.SetText(kLayer, "log.level", "warn"));
    return REX_PATHS().user_root.Set(kLayer, user_root);
  }
};

// Loads the title to identify its content folder, without executing PPC code:
// a runtime with no image selector loads in tool mode.
rex::Result<Sw2DlcReport> Install(const std::filesystem::path& game_root,
                                  const std::filesystem::path& dlc_root) {
  rex::kernel::TitleRuntime title;
  REX_TRY_VOID(title.GetTitlePaths().game_root.Set(game_root));
  REX_TRY_VOID(title.GetTitlePaths().entry.Set(
      std::string("Samurai Warriors 2 Title Update #3\\default.xex")));
  REX_TRY_VOID(title.Load());
  return sw2_install_dlc(title, dlc_root);
}

int InstallerMain(InstallerApp& app, const rex::CLIArgList& args) {
  const auto& all = args.GetAll();
  if (all.size() != 3) {
    std::cerr << "Usage: sw2_install_dlc <game root> <DLC root> <user data root>\n";
    return static_cast<int>(rex::ExitCode::kUsage);
  }
  const auto game_root = std::filesystem::absolute(rex::string::to_path(all[0]));
  const auto dlc_root = std::filesystem::absolute(rex::string::to_path(all[1]));
  app.user_root = std::filesystem::absolute(rex::string::to_path(all[2]));
  bool success = false;
  if (app.Init(rex::CLIArgList::Parse(std::span<const std::string>{}))) {
    const auto report = Install(game_root, dlc_root);
    if (report) {
      success = report->success;
      (success ? std::cout : std::cerr) << report->message << '\n';
    } else {
      std::cerr << "Cannot load Title Update #3 for DLC installation: "
                << report.error().GetDescription() << '\n';
    }
  }
  const int code = app.Shutdown();
  return success ? code : 1;
}

}  // namespace

REX_CONSOLE_APP_MAIN(InstallerApp, InstallerMain)
